#!/usr/bin/env python3
"""
Скрипт для записи метаданных из JSON файлов Google Takeout в медиафайлы.
Записывает: дату съёмки, GPS координаты, описание.
Также синхронизирует файловую дату с EXIF датой.

Использование:
  Тест на одном файле:
    python3 sync_metadata.py --test /path/to/file.jpg

  Обработать всю папку:
    python3 sync_metadata.py /path/to/Takeout/folder

  Указать количество воркеров (по умолчанию 8):
    python3 sync_metadata.py --workers 16 /path/to/Takeout/folder
"""

import os
import sys
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed


def find_json_for_media(media_path):
    """Ищет JSON файл для медиафайла."""
    directory = os.path.dirname(media_path)
    filename = os.path.basename(media_path)

    # Возможные варианты имён JSON
    candidates = [
        f"{filename}.supplemental-metadata.json",
        f"{filename}.json",
        # Обрезанные имена (Google иногда обрезает)
        f"{filename}.supplemental-m.json",
    ]

    for candidate in candidates:
        json_path = os.path.join(directory, candidate)
        if os.path.exists(json_path):
            return json_path

    return None


def parse_json_metadata(json_path):
    """Извлекает метаданные из JSON."""
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    result = {}

    # Дата съёмки
    if 'photoTakenTime' in data and 'timestamp' in data['photoTakenTime']:
        ts = int(data['photoTakenTime']['timestamp'])
        dt = datetime.fromtimestamp(ts, timezone.utc)
        result['date'] = dt.strftime('%Y:%m:%d %H:%M:%S')
        result['date_raw'] = data['photoTakenTime'].get('formatted', '')

    # GPS координаты
    geo = data.get('geoData') or data.get('geoDataExif')
    if geo and geo.get('latitude') != 0 and geo.get('longitude') != 0:
        result['gps'] = {
            'lat': geo['latitude'],
            'lon': geo['longitude'],
            'alt': geo.get('altitude', 0)
        }

    # Описание
    desc = data.get('description', '').strip()
    if desc:
        result['description'] = desc

    return result


def build_exiftool_args(metadata, media_path):
    """Строит аргументы для exiftool."""
    args = ['exiftool', '-overwrite_original']

    if 'date' in metadata:
        date_str = metadata['date']
        args.extend([
            f'-DateTimeOriginal={date_str}',
            f'-CreateDate={date_str}',
            f'-ModifyDate={date_str}',
        ])

    if 'gps' in metadata:
        gps = metadata['gps']
        lat, lon, alt = gps['lat'], gps['lon'], gps['alt']

        lat_ref = 'N' if lat >= 0 else 'S'
        lon_ref = 'E' if lon >= 0 else 'W'

        args.extend([
            f'-GPSLatitude={abs(lat)}',
            f'-GPSLatitudeRef={lat_ref}',
            f'-GPSLongitude={abs(lon)}',
            f'-GPSLongitudeRef={lon_ref}',
        ])
        if alt:
            args.append(f'-GPSAltitude={alt}')

    if 'description' in metadata:
        args.append(f'-ImageDescription={metadata["description"]}')

    args.append(media_path)
    return args


def sync_file_date(media_path):
    """Синхронизирует файловую дату с EXIF DateTimeOriginal."""
    args = ['exiftool', '-overwrite_original', '-FileModifyDate<DateTimeOriginal', media_path]
    subprocess.run(args, capture_output=True, text=True)


def process_single_file(media_path, verbose=True):
    """Обрабатывает один медиафайл."""
    if verbose:
        print(f"\n{'='*60}")
        print(f"Файл: {media_path}")

    # Ищем JSON
    json_path = find_json_for_media(media_path)
    if not json_path:
        if verbose:
            print("  JSON не найден, пропускаю")
        return False

    if verbose:
        print(f"  JSON: {os.path.basename(json_path)}")

    # Парсим метаданные
    try:
        metadata = parse_json_metadata(json_path)
    except Exception as e:
        if verbose:
            print(f"  Ошибка парсинга JSON: {e}")
        return False

    if verbose:
        print(f"  Метаданные из JSON:")
        if 'date' in metadata:
            print(f"    Дата: {metadata['date']} ({metadata.get('date_raw', '')})")
        if 'gps' in metadata:
            gps = metadata['gps']
            print(f"    GPS: {gps['lat']}, {gps['lon']} (alt: {gps['alt']})")
        if 'description' in metadata:
            print(f"    Описание: {metadata['description']}")

    if not metadata:
        if verbose:
            print("  Нет данных для записи")
        return False

    # Записываем EXIF
    args = build_exiftool_args(metadata, media_path)
    if verbose:
        print(f"  Команда exiftool:")
        print(f"    {' '.join(args[:5])}...")

    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode != 0:
        if verbose:
            print(f"  Ошибка exiftool: {result.stderr}")
        return False

    # Синхронизируем файловую дату
    if 'date' in metadata:
        sync_file_date(media_path)
        if verbose:
            print("  Файловая дата синхронизирована с EXIF")

    if verbose:
        print("  OK!")

    return True


def process_file_worker(media_path, verbose=False):
    """Воркер для обработки одного файла. Возвращает статус."""
    try:
        if process_single_file(media_path, verbose=verbose):
            return 'processed', media_path, None
        else:
            return 'skipped', media_path, None
    except Exception as e:
        return 'error', media_path, str(e)


def process_directory(directory, verbose=False, workers=8):
    """Обрабатывает всю директорию в несколько потоков."""
    processed = 0
    skipped = 0
    errors = 0

    media_extensions = {'.jpg', '.jpeg', '.heic', '.png', '.mp4', '.mov', '.webp', '.gif'}

    # Собираем все медиафайлы
    media_files = []
    print("Сканирование файлов...")
    for root, dirs, files in os.walk(directory):
        for name in files:
            ext = os.path.splitext(name)[1].lower()
            if ext in media_extensions:
                media_files.append(os.path.join(root, name))

    total_files = len(media_files)
    print(f"Найдено {total_files} медиафайлов, запуск {workers} воркеров...")

    # Обрабатываем в пуле потоков
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(process_file_worker, path, verbose): path
            for path in media_files
        }

        for future in as_completed(futures):
            status, path, error = future.result()

            if status == 'processed':
                processed += 1
            elif status == 'skipped':
                skipped += 1
            else:
                errors += 1
                print(f"Ошибка {path}: {error}")

            total = processed + skipped + errors
            if total % 500 == 0 and not verbose:
                print(f"Прогресс: {total}/{total_files} ({processed} обработано, {skipped} пропущено, {errors} ошибок)")

    print(f"\nГотово!")
    print(f"Обработано: {processed}")
    print(f"Пропущено: {skipped}")
    print(f"Ошибок: {errors}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    # Проверяем флаги
    verbose = '--verbose' in sys.argv or '-v' in sys.argv
    args = [a for a in sys.argv[1:] if a not in ('--verbose', '-v')]

    # Парсим --workers
    workers = 8
    filtered_args = []
    i = 0
    while i < len(args):
        if args[i] in ('--workers', '-w') and i + 1 < len(args):
            workers = int(args[i + 1])
            i += 2
        else:
            filtered_args.append(args[i])
            i += 1
    args = filtered_args

    if not args:
        print(__doc__)
        sys.exit(1)

    if args[0] == '--test':
        if len(args) < 2:
            print("Укажите путь к файлу для теста")
            sys.exit(1)
        process_single_file(args[1], verbose=True)
    else:
        path = args[0]
        if os.path.isfile(path):
            process_single_file(path, verbose=True)
        elif os.path.isdir(path):
            process_directory(path, verbose=verbose, workers=workers)
        else:
            print(f"Путь не найден: {path}")
            sys.exit(1)


if __name__ == '__main__':
    main()
