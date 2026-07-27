# Запуск CN Reliability

## Требования

- Windows;
- Python 3.11;
- файл `requirements.txt`

Структура проекта:

```text
project_name/
├── .venv/
├── mpcd_ch/
│   ├── requirements.txt
│   ├── mpcd_ch_bandwidth.py
│   ├── algorithm.py
│   ├── generator.py
│   └── output_data.py
└── results/
```

## Первичная установка

Откройте PowerShell в папке `main`.

Создайте виртуальное окружение:

```powershell
python -m venv .venv
```

Активируйте его:

```powershell
Windows:
.\.venv\Scripts\activate
Linux:
source ./.venv/bin/activate
```

Установите зависимости из `requirements.txt`:

```powershell
python -m pip install --upgrade pip
python -m pip install -r .\mpcd_ch\requirements.txt
```


## Запуск

При каждом новом открытии PowerShell сначала активируйте `.venv`:

Затем запустите BAT-файл:

```powershell
Windows:
.\mpcd_ch\run.bat
```

или один из тестовых примеров

```powershell
python -m mpcd_ch.mpcd_ch_bandwidth a:1 m:1 ii:0 io:0 of:".\mpcd_ch_results\test"
```

`run.bat` запускает модуль `mpcd_ch.mpcd_ch_bandwidth` и сохраняет выходные файлы в папку `mpcd_ch_results`.

Параметры запуска можно изменить непосредственно в `run.bat`:

```bat
python -m mpcd_ch.mpcd_ch_bandwidth a:1 m:0 ii:0 io:0 gd:5 cn:3 e:1 re:6 ep:0 ev:0 of:"%CD%\mpcd_ch_results"
```

> `run.bat` использует команду `python`, поэтому перед запуском должно быть активировано виртуальное окружение `.venv`.