# Запуск CN Reliability

## Требования

- Windows;
- Python 3.11;
- файл `requirements.txt`

Структура проекта:

```text
project_name/
├── .venv/
├── opcd/
│   ├── requirements.txt
│   ├── cn_reliability.py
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
python -m pip install -r .\opcd\requirements.txt
```

Если PowerShell запрещает активацию окружения:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
```

## Запуск

При каждом новом открытии PowerShell сначала активируйте `.venv`:

```powershell
.\.venv\Scripts\Activate.ps1
```

Затем запустите BAT-файл:

```powershell
Windows:
.\opcd\run.bat
```

или один из тестовых примеров

```powershell
python -m opcd.opcd_bandwidth m:1 of:./opcd_results/res_1
python -m opcd.opcd_bandwidth m:2 of:./opcd_results/res_2
python -m opcd.opcd_bandwidth m:3 of:./opcd_results/res_3
```

`run.bat` запускает модуль `opcd.opcd_bandwidth` и сохраняет выходные файлы в папку `opcd_results`.

Параметры запуска можно изменить непосредственно в `run.bat`:

```bat
python -m opcd.opcd_bandwidth m:0 ii:0 io:0 pn:10 ev:0 ep:0 bl:10 bh:100 of:"%CD%\opcd_results"
```

> `run.bat` использует команду `python`, поэтому перед запуском должно быть активировано виртуальное окружение `.venv`.