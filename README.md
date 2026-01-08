# Google Takeout Improver

Набор Python-скриптов для обработки экспорта Google Photos из Google Takeout.

## Проблема

Google Takeout экспортирует фотографии с рядом неудобств:
- Множество zip-архивов вместо единой папки
- Метаданные (дата съёмки, GPS, описание) хранятся в отдельных JSON-файлах, а не в EXIF
- Дубликаты фотографий в разных альбомах
- Мусорные файлы (JSON, скриншоты)

## Решение

Скрипты выполняются последовательно по номерам:

### 1. Распаковка архивов

```bash
python3 1_unpack_all.py
```

Распаковывает все `takeout*.zip` архивы в папку `takeout_unpacked`.

### 2. Удаление дубликатов

```bash
python3 2_remove_duplicates.py
```

Находит дубликаты по MD5-хэшу и удаляет их. При выборе какой файл оставить, предпочитает файлы в папках `Фото YYYY` (годовые альбомы Google Photos).

### 3. Синхронизация метаданных

```bash
python3 3_sync_metadata.py takeout_unpacked
```

Читает JSON-файлы Google Takeout и записывает метаданные в EXIF медиафайлов:
- Дата съёмки (DateTimeOriginal, CreateDate, ModifyDate)
- GPS-координаты
- Описание

Также синхронизирует файловую дату с EXIF.

**Опции:**
- `--test <файл>` — обработать один файл с подробным выводом
- `--workers N` — количество потоков (по умолчанию 8)
- `--verbose` — подробный вывод

**Требования:** [ExifTool](https://exiftool.org/)

### 4. Удаление мусора

```bash
python3 4_remove_trash.py
```

Удаляет:
- Все JSON-файлы
- Файлы, начинающиеся с `Screenshot`
- Пустые директории

## Требования

- Python 3.10+
- [ExifTool](https://exiftool.org/) (для скрипта 3)

Установка ExifTool:
```bash
# macOS
brew install exiftool

# Ubuntu/Debian
sudo apt install libimage-exiftool-perl
```

## Типичный workflow

```bash
# 1. Скачать все архивы Google Takeout в одну папку
# 2. Запустить скрипты по порядку:

python3 1_unpack_all.py
python3 2_remove_duplicates.py
python3 3_sync_metadata.py takeout_unpacked
python3 4_remove_trash.py takeout_unpacked

# 3. Готово! В папке takeout_unpacked — чистые фото с правильными метаданными
```
