<div align="center">

# 📚 MoodleBot

**Every assignment deadline from UFSC's Moodle, in one sorted table.**

![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white)
![Selenium](https://img.shields.io/badge/selenium-4.6%2B-43B02A?logo=selenium&logoColor=white)
![License](https://img.shields.io/badge/license-All%20rights%20reserved-F47B20)

</div>

MoodleBot signs in to [presencial.moodle.ufsc.br](https://presencial.moodle.ufsc.br), visits every course of the current semester, and collects each activity that has a due date, along with your submission status. You no longer have to open every course page to find out what is due.

---

## ✨ Features

| | |
|---|---|
| 🔐 **Sign-in** | Automatic login, including accounts with more than one enrolment (curriculum number). |
| 🗂️ **Discovery** | Finds every course of the current semester on its own. |
| ⏰ **Deadlines** | Reads the `Vencimento:` date and time of each activity. You can show upcoming work only, or include overdue work. |
| ✅ **Status** | Opens each activity and reads its submission status. |
| 🎯 **Results** | A live table sorted by deadline, headed by what matters: *“2 pendentes · a próxima vence em 4 h”*. Every row shows its time left (*em 5 h*, *há 1 dia*). |
| 📤 **Export** | Saves the full table as a UTF-8 CSV file that opens correctly in Excel. |
| 📝 **Notes** | A personal notes tab for each user, saved on your computer. |
| 🌗 **Native look** | Follows the Windows light/dark setting, uses Segoe UI Variable on Windows 11, stays sharp at any display scaling, and works with the keyboard alone (Enter, Tab, Esc, Ctrl+S). |

### Results legend

Every status has a symbol and a word, so colour is never the only cue. Red always means *look at this*.

| Status | Meaning |
|---|---|
| ○ Pendente | Not submitted yet, and the deadline has not passed |
| ✓ Enviada (grey) | Submitted, including late submissions |
| ✕ Atrasada (red) | Not submitted, and the deadline has passed |
| ? Sem status (red) | The status could not be read; check the activity on Moodle |

---

## 🚀 Getting started

**You need:** Python 3.10+ and Google Chrome.

```powershell
git clone https://github.com/jpebecker/moodle_task_bot.git
cd moodle_task_bot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

You don't need to set up a driver: Selenium Manager downloads the ChromeDriver that matches your Chrome automatically.

### Run the tests

```powershell
python -m unittest
```

---

## 📦 Build a standalone `.exe`

```powershell
pip install pyinstaller
python build.py
```

The executable is written to `dist/MoodleBot.exe`. Run `build.py` from the project root, because PyInstaller looks for `main.py` and `assets/` relative to the working directory. After a build, start the `.exe` from outside the project folder to confirm that the assets were bundled.

---

## ⚙️ How it works

```mermaid
flowchart LR
    A[Login] --> B{More than one<br/>enrolment?}
    B -- yes --> C[Pick one]
    B -- no --> D[Courses of the<br/>current semester]
    C --> D
    D --> E[Activities with<br/>'Vencimento:']
    E --> F[Submission status]
    F --> G[Sorted table + CSV]
```

All browser work runs in one background Chrome session, so the window stays responsive. If something fails during a scan, for example a network drop, the results collected so far stay on screen and Chrome is closed. Chrome is also closed when you close the app.

### Project structure

```
moodle_task_bot/
├── main.py             # Entry point
├── app_interface.py    # Tkinter UI, flow control, credentials, CSV export
├── web_functions.py    # Selenium: login, courses, activities, status, date parsing
├── test_moodlebot.py   # Unit tests: date parsing, row status, deadline formatting
├── build.py            # PyInstaller packaging
├── requirements.txt
└── assets/             # Application icon
```

---

## 🔒 Credentials & privacy

- If you tick **Lembrar meu login**, your login is stored in the **Windows Credential Manager** (through [`keyring`](https://pypi.org/project/keyring/)), protected by your Windows account. It is saved only after Moodle accepts it, so a typo never replaces a working login.
- To remove it, click **Esquecer login salvo** on the login screen, or delete the `MoodleBot` entry in Credential Manager.
- Older versions kept an encrypted password and its key in `Documents\Moodle_Credentials`. The new version deletes those files on first launch, so you need to enter your password once more.
- Notes are plain text files in `Documents\Moodle_notes\<user>_notes.txt`.
- Nothing is sent anywhere except to UFSC's Moodle.

---

## ⚠️ Known limitations

- The scraper depends on Moodle UFSC's current HTML. If the site's layout changes, the CSS selectors in `web_functions.py` may need updates.
- Only activities with a `Vencimento:` line in their description are collected.
- Activities that are not assignments have no submission table, so they show as *Sem status*.
- The results are a convenience, not a replacement for checking Moodle yourself.

---

## 📄 License

© 2025 Becker — All rights reserved. No permission is granted to use, copy, modify or distribute this software without written consent.
