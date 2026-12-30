# Заявка на додавання до каталогу LBK Launcher

- **Назва гри:** Dungeons of Dredmor
- **Steam AppID:** `98800`
- **Платформи:** Steam, GOG (Windows, Steam Deck / Linux через Proton)
- **Охоплення:** 100% тексту (6 454 рядки у 34 XML: базова гра + *Realm of the Diggle Gods* + *Conquest of the Wizardlands*), калібрований український шрифт (`fonts/Austin.ttf`), 378 графічних UI PNG-текстур і бінарний дельта-патч `Dungeons of Dredmor.exe` (781 рядок логу/UI/досягнень + фікс спавну монстрів).
- **Репозиторій:** https://github.com/fritzenko/dungeons-of-dredmor-ukrainian-localization
- **Пряме посилання на інсталятор (v1.0.0):** https://github.com/fritzenko/dungeons-of-dredmor-ukrainian-localization/releases/download/v1.0.0/Dredmor_UK_Installer_v1.0.exe
- **Тихе встановлення (CLI):**
  ```powershell
  Dredmor_UK_Installer_v1.0.exe --install "<game_dir>" --silent
  # або
  Dredmor_UK_Installer_v1.0.exe /S /D="<game_dir>"
  ```
- **Тихе видалення (CLI):**
  ```powershell
  Dredmor_UK_Installer_v1.0.exe --restore "<game_dir>" --silent
  ```
- **Перевірка статусу (CLI):**
  ```powershell
  Dredmor_UK_Installer_v1.0.exe --status "<game_dir>"
  ```
- **Іконка / обкладинка:** `docs/images/dredmor_uk_logo_square.jpg` та `docs/images/dredmor_uk_banner.jpg`
