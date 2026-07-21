# Запуск CN Reliability

## Требования

- Windows;
- Python 3.11;
- файл `requirements.txt` рядом с `run.bat`.

Структура проекта:

```text
main/
├── .venv/
├── script_1/
│   ├── requirements.txt
│   ├── run.bat
│   ├── cn_reliability_001.py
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
.\.venv\Scripts\Activate.ps1
```

Установите зависимости из `requirements.txt`:

```powershell
python -m pip install --upgrade pip
python -m pip install -r .\script_1\requirements.txt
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
.\script_1\run.bat
```

`run.bat` запускает модуль `script_1.cn_reliability_001` и сохраняет выходные файлы в папку `results`.

Параметры запуска можно изменить непосредственно в `run.bat`:

```bat
python -m script_1.cn_reliability_001 a:2 m:0 ii:0 io:0 gd:5 cn:3 e:1 re:6 ep:0 ev:0 of:"%CD%\results"
```

> `run.bat` использует команду `python`, поэтому перед запуском должно быть активировано виртуальное окружение `.venv`.