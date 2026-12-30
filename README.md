<p align="center">
  <img src="docs/images/dredmor_uk_banner.jpg" alt="Dungeons of Dredmor — Українська локалізація" width="100%">
</p>

# Dungeons of Dredmor — Українська локалізація (100%)

[![Release](https://img.shields.io/github/v/release/fritzenko/dungeons-of-dredmor-ukrainian-localization?label=Реліз&color=d4af55)](https://github.com/fritzenko/dungeons-of-dredmor-ukrainian-localization/releases/latest)
[![Coverage](https://img.shields.io/badge/Переклад-100%25%20(6%20454%20рядки)-2e8b57)](#особливості-локалізації)
[![Platform](https://img.shields.io/badge/Платформи-Steam%20%7C%20GOG%20%7C%20Steam%20Deck-1f6feb)](#встановлення)
[![License](https://img.shields.io/badge/Ліцензія-MIT-blue)](LICENSE)

Повна неофіційна українська локалізація (українізатор) для **Dungeons of Dredmor** (Steam та GOG): базова гра, обидва великі доповнення (**«Царство Богів Дігглів» / Realm of the Diggle Gods** та **«Підкорення Чарівних земель» / Conquest of the Wizardlands**), калібрований український шрифт, **378 графічних UI-текстур** і безпечний бінарний дельта-патч виконуваного файлу (бойовий лог, події, досягнення, 13 вшитих навичок і виправлення движкового багу).

---

## Завантаження (v1.0.0)

| Файл | Розмір | Призначення |
|---|---|---|
| [**Dredmor_UK_Installer_v1.0.exe**](https://github.com/fritzenko/dungeons-of-dredmor-ukrainian-localization/releases/download/v1.0.0/Dredmor_UK_Installer_v1.0.exe) | 11.15 МБ | Самодостатній інсталятор для Windows (автопошук гри, 1 клік, резервна копія) |
| [**Dredmor_UK_Installer_v1.0.zip**](https://github.com/fritzenko/dungeons-of-dredmor-ukrainian-localization/releases/download/v1.0.0/Dredmor_UK_Installer_v1.0.zip) | 11.13 МБ | Архів з інсталятором та інструкцією `README_UK.txt` |
| [**SHA256.txt**](https://github.com/fritzenko/dungeons-of-dredmor-ukrainian-localization/releases/download/v1.0.0/SHA256.txt) | 330 Б | Контрольні суми SHA-256 для перевірки файлів |

> **Усі релізи:** [github.com/fritzenko/dungeons-of-dredmor-ukrainian-localization/releases](https://github.com/fritzenko/dungeons-of-dredmor-ukrainian-localization/releases/latest)

---

## Особливості локалізації

* **100% переклад усіх ігрових баз даних (`6 454` рядки у 34 XML-файлах):** усі 705 предметів, 447 заклять, 48 гілок навичок, 325 здібностей, 161 монстр (разом із таксонами), інкрустації, рецепти крафту, кімнати, генератор назв підземель/артефактів/чарівників, навчання, репліки монстрів, сувої, фонтани та статуї Богів Дігглів — базова гра + **Realm of the Diggle Gods** + **Conquest of the Wizardlands**.
* **Літературний переклад зі збереженням фірмового гумору Dredmor:** живі жарти, каламбури й абсурдний стиль оригіналу зі збереженням впізнаваного лору (*Діггл, Лютефіск, Блоббі, Бракс, Зоркмід, Лорд Дредмор, Кронг, Інконсеквенція* — див. [glossary.md](glossary.md)).
* **Калібрований український шрифт (`fonts/Austin.ttf`):** точна відповідність ширини гліфів оригіналу (`0.477 em`) та відкалібровані метрики `hhea`/`OS/2` без обрізання діакритики над **`Ї, Й, Ґ, Є`** (`0` відсутніх гліфів по всій грі).
* **378 локалізованих UI PNG-файлів:** головне меню, вибір складності, вибір навичок, лаунчер, налаштування, екран героя, книга вмінь (`Книга вмінь` / `Очки вмінь:` / `Вчити!`), вікно крафту й інкрустації, панель швидкого доступу, **4 вступні та фінальний сувої лору**, банери подій (**`Новий рівень!`**, **`КРОНГУ`**, **`Лютефіск для Бога Лютефіску`**, **`Монстрозоопарк — ЗАЧИЩЕНО!`**, квести, фонтан, крадіжка/знахідка) та **всі 13 бойових спливаючих написів** (`БЛОК`, `КРИТ!`, `Контра!`, `ухил`, `ОПІР`, `ВІДБИТО`, `СПЛЕСК!`, `Спаплюжено`, `ТОРТОГРАД`, `Зламано!`, `КРАДІЖ!`, `Немає болтів!`, `ГЕРОЇЧНИЙ ВАНДАЛІЗМ`).
* **Безпечний бінарний дельта-патч `Dungeons of Dredmor.exe` (Steam v1.1.4):** чиста read-only PE-секція `.ua` з **781** вшитим рядком (бойовий і подієвий лог, побічні квести Інконсеквенції, Ковадло Кронга, досягнення, статистика, вікно виходу, 13 базових навичок, 43 предмети, 5 заклять, підказки типів предметів) + **1-байтне виправлення движкового багу `GetMonsterDataByName`**, що усуває краш при генерації кімнат із локалізованими `displayName` монстрів.
* **Автоматичний QA-аудит і живе тестування (`0` помилок, `0` крашів):** перевірено всі перехресні XML-посилання (0 нових битих посилань; додатково виправлено ванільний баг `Wooden Bolts` у навчанні), усі гліфи шрифту та живий запуск гри.

<p align="center">
  <img src="docs/images/ukrainian_font_preview.png" alt="Український шрифт Austin.ttf" width="90%">
</p>

---

## Встановлення

### Windows (графічний інсталятор — рекомендовано)

1. Закрийте **Dungeons of Dredmor**.
2. Завантажте й запустіть [**`Dredmor_UK_Installer_v1.0.exe`**](https://github.com/fritzenko/dungeons-of-dredmor-ukrainian-localization/releases/latest).
   > *Якщо Windows SmartScreen покаже попередження для нового непідписаного файлу — натисніть «Докладніше» → «Виконати все одно». Повний вихідний код інсталятора відкритий у [`installer/DredmorUkInstaller.cs`](installer/DredmorUkInstaller.cs).*
3. Інсталятор автоматично знайде теку гри (Steam або GOG) і визначить наявні DLC — натисніть **«Встановити українізатор»** (1–2 секунди). Оригінальні файли автоматично зберігаються у `_ukrainizer_backup`.
4. Запускайте гру — українська мова активна одразу!

<p align="center">
  <img src="docs/images/installer_preview.png" alt="Вікно інсталятора Dungeons of Dredmor — Українізатор" width="640">
</p>

### Тихий режим (CLI / LBK Launcher / Steam Deck через Proton)

```powershell
# Тихе встановлення
Dredmor_UK_Installer_v1.0.exe --install "C:\Шлях\до\Dungeons of Dredmor" --silent

# Альтернативний синтаксис (NSIS/Inno-сумісний)
Dredmor_UK_Installer_v1.0.exe /S /D="C:\Шлях\до\Dungeons of Dredmor"

# Повне відновлення оригіналів
Dredmor_UK_Installer_v1.0.exe --restore "C:\Шлях\до\Dungeons of Dredmor" --silent

# Перевірка стану встановлення
Dredmor_UK_Installer_v1.0.exe --status "C:\Шлях\до\Dungeons of Dredmor"
```

---

## Контрольні суми (SHA-256)

```text
Dredmor_UK_Installer_v1.0.exe (11 691 008 байт): 390E3962E165F5C8C5D1A576474FEBD4FC938065F1F52CBB4986C045A738EFA4
Dredmor_UK_Installer_v1.0.zip (11 674 631 байт): 1566EDD67D4DC99669CAD9FFE35EF261456C8B290FB403C54179BD2B28ED2B9E
```

---

## Часті запитання (FAQ)

* **Чи працюють збереження та досягнення Steam?**
  Так. Типи предметів перекладено виключно у функції рендерингу підказок, тому серіалізація збережень і досягнення Steam залишаються повністю сумісними (для старої збереженої гри, розпочатої англійською, рекомендується почати нового персонажа, щоб уникнути змішування назв предметів).
* **Що робити, якщо в мене лише базова гра без DLC або версія GOG?**
  Інсталятор автоматично перевіряє наявність тек `expansion` та `expansion3` і встановлює лише відповідні файли. Якщо `Dungeons of Dredmor.exe` має іншу контрольну суму (наприклад, GOG-збірка), інсталятор безпечно пропустить бінарний дельта-патч `.exe`, але повністю встановить шрифт, усі XML-бази та 378 UI-текстур.
* **Як повернути англійську мову?**
  Запустіть інсталятор знову та натисніть **«Відновити оригінал»** — усі файли з `_ukrainizer_backup` буде повернено побайтово.
* **Знайшли одрук, неперекладений рядок чи графічний артефакт?**
  Створіть [Issue](https://github.com/fritzenko/dungeons-of-dredmor-ukrainian-localization/issues) (бажано зі скріншотом) або надішліть Pull Request із правкою у `translations/*.json`.

---

## Структура репозиторію та збірка з вихідного коду

Репозиторій містить **лише** відкриті інструменти, код інсталятора та українські таблиці перекладу (без жодних оригінальних ресурсів, шрифтів чи виконуваних файлів гри):

```text
├── glossary.md                           # Глосарій власних назв, характеристик і термінів Dredmor
├── installer/
│   ├── DredmorUkInstaller.cs             # Повний код Windows-інсталятора (C# / .NET Framework 4.x)
│   └── dredmor_uk.ico                    # Іконка інсталятора
├── tools/
│   ├── extract_strings.py                # Екстрактор рядків із XML гри
│   ├── build_font.py                     # Генератор каліброваного українського шрифту Austin_ua.ttf
│   ├── build_and_validate.py             # Збірка та крос-референсна валідація всіх 34 XML
│   ├── qa_audit.py                       # QA-аудит JSON, перехресних посилань і гліфів шрифту
│   ├── patch_exe.py                      # Бінарний PE-патчер секції .ua (781 рядок + фікс монстрів)
│   ├── apply_and_restore.py              # Пряме застосування та відкат у робочій теці гри
│   ├── build_ui_pngs_*.py                # Генератори 378 локалізованих графічних UI PNG
│   ├── build_installer_payload.py        # Пакувальник дельта-payload (uk_patch_payload.dat)
│   ├── build_installer.ps1               # Повна збірка EXE + ZIP + SHA256.txt
│   └── auto_test_game.py                 # Автоматизований живий тест у віконному режимі
├── translations/                         # 17 JSON-таблиць українського перекладу (6 454 рядки)
└── docs/                                 # Інструкція, Steam Guide (BBCode), картка LBK Launcher, прев'ю
```

Щоб зібрати інсталятор самостійно (потрібна ліцензійна копія **Dungeons of Dredmor**, Python 3.10+ із `lxml`, `Pillow`, `numpy`, `opencv-python`, `fonttools`, Windows із вбудованим `.NET Framework csc.exe`):

1. Скопіюйте вміст репозиторію в теку `<Dungeons of Dredmor>\localization_ua\` (перейменувавши `tools` → `scripts`, `translations` → `strings`).
2. Помістіть оригінальні файли своєї копії гри у `<Dungeons of Dredmor>\localization_ua\backup\`.
3. Зберіть шрифт та UI-графіку (`build_font.py` і `build_ui_pngs_*.py`), а потім запустіть:
   ```powershell
   powershell -ExecutionPolicy Bypass -File localization_ua\scripts\build_installer.ps1
   ```

---

## Ліцензія та відмова від відповідальності

Код інструментів та інсталятора поширюється під ліцензією **MIT** ([LICENSE](LICENSE)).
Це неофіційна фанатська локалізація, яка не пов'язана з Gaslamp Games, Inc. і не поширює жодних захищених авторським правом ресурсів гри.
