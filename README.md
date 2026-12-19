# JJK Spells — аддон для Iron's Spells 'n Spellbooks (NeoForge 1.21.1)

11 заклинаний по мотивам «Магической битвы»; тратят **ману Iron's Spells**, используют её кулдауны, школы и силу заклинаний.

| Персонаж | Заклинание (id) | Школа |
|---|---|---|
| Хигурума | judgment_domain, confiscation, executioner_sword, judgeman_gavel | Holy |
| Сукуна | dismantle, cleave_web, fuga, world_slash, malevolent_shrine | Evocation / Fire |
| Махорага | mahoraga_wheel, mahoraga_might | Ender / Blood |

## Сборка
1. Скопируйте `gradlew`, `gradlew.bat` и папку `gradle/wrapper` из NeoForge MDK 1.21.1
   (github.com/NeoForgeMDKs/MDK-1.21.1-ModDevGradle) в корень этого проекта. Нужна Java 21.
2. В `gradle.properties` впишите ID файлов CurseForge (число из ссылки `.../files/<ID>`):
   `irons_spellbooks_curse_file` (проект 855414, 1.21.1 NeoForge), `geckolib_curse_file` (388172), `curios_curse_file` (309927).
   Альтернатива: официальный maven Iron's Spells — https://iron.wiki/developers (зависимости `io.redspace:irons_spellbooks`).
3. `./gradlew build` → jar в `build/libs/`.

## Установка
Положите jar в `mods/` рядом с Iron's Spells 'n Spellbooks (3.16+) для 1.21.1.
Свитки новых заклинаний появятся в творческом меню Iron's Spells, а также как обычная добыча/крафт через книги и чернила.

## Настройка
`config/jjkspells-common.toml` — вкл/выкл ломание блоков и максимальная прочность ломаемых блоков.
Мана, кулдаун, редкость и школа каждого заклинания правятся в серверном конфиге Iron's Spells (`irons_spellbooks-server.toml`).

## Сборка без установки чего-либо (GitHub Actions)
1. Создайте новый репозиторий на github.com и загрузите в него все файлы проекта (включая папку `.github`).
2. Откройте вкладку **Actions** → запустится workflow **Build jar**.
3. Когда он станет зелёным, откройте запуск и скачайте архив **jjkspells-jar** внизу страницы — внутри готовый jar.
