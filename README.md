# SpongeBob Story Co-op

Experimental online story co-op for **SpongeBob SquarePants: Battle for Bikini Bottom – Rehydrated (2020)**.

> **EARLY, UNFINISHED PROTOTYPE — NOT A PLAYABLE RELEASE.**
> Full campaign co-op is not implemented. Connection failures, stuttering, input bugs and incomplete cleanup remain under investigation. This repository contains experimental source snapshots and documentation, not a validated playable release. Developer packages can be built locally; no Developer Alpha is ready.

[Русское описание](#russian) · [Build and install](docs/BUILDING.md) · [Source and offline tests](docs/SOURCE.md) · [Validation status](docs/STATUS.md) · [Known issues](KNOWN_ISSUES.md) · [Roadmap](ROADMAP.md)

Russian-speaking developers: **[script execution and supervised shutdown guide](docs/RUNNING.ru.md)**. The guide separates commands available in this source checkout from game-launch commands that require a complete, separately validated test package.

## What we are building

Two players on **two separate Windows PCs**, each with their own game instance, input, character and camera. One player runs an authoritative listen server; the other joins through the game's native Steam session and Unreal Engine networking systems.

The intended result is online story co-op with host-authoritative progression and separate cooperative saves. It is **not split-screen**, streaming or Parsec. Each participant needs their own legitimately licensed Steam copy and account.

## What has actually been tested

Earlier development builds demonstrated the following in controlled two-PC sessions, primarily in **SpongeBobHouse**:

- Native Steam Host/Join and authenticated player identities.
- Independent movement, cameras and player ownership.
- Client-first disconnect while the host remains operational.
- Reconnection to the same running host in the verified R2 configuration.

**These are historical, build-specific results. They do not certify every newer candidate.** The newer HostContext-v1 experiment has promising local smoothness observations, but its two-PC acceptance is incomplete: a remote-controller check stopped the host before admission completed. A separate error-cleanup candidate has passed offline tests only.

The original strict M2b result remains **24/25**. Complete engine-owned native cleanup is unproven; the accepted development scope retains process-scoped draining. See [validation status](docs/STATUS.md) for what this means.

## What is not ready

- Shared campaign progression, collectibles, currency, unlocks and cooperative saves.
- Reliable team-wide map travel and broad campaign or boss compatibility.
- A proven fix for recurring microstutters across both endpoints.
- General player installation, a release candidate or a supported public build.

Do not treat a successful connection in one room as a playable cooperative campaign.

## Download and installation

**There is no ready-to-play release.** Developers can now [build complete local packages and install them into a separate test copy](docs/BUILDING.md). Lua, C++ and Python source for the host cleanup candidate and Minimal-v9 client is available under [runtimes/](runtimes/). Game files, UE4SS binaries, mod binaries and deployable package manifests are intentionally omitted. Cloning it does not install the mod.

Read [source layout, offline test commands and build limitations](docs/SOURCE.md) before using the code. Both profiles have been compiled and packaged offline. The newly built packages have not been run in-game; current HostContext remote admission remains unresolved.

Private development tests use a separate game copy, backed-up saves, original-file guards and supervised shutdown. Ordinary gameplay should not include heavy development observers or profilers. Any future tester package must document its exact supported game build, dependencies, hashes, installation and removal steps before use.

## Development direction

The immediate priority is safe error-path cleanup and HostContext remote-player validation, followed by controlled functional and smoothness checks. Campaign synchronization and Developer Alpha remain blocked. There is no release date; planned features are not promises.

See [ROADMAP.md](ROADMAP.md) and the [architecture overview](docs/ARCHITECTURE.md). For reports, read [CONTRIBUTING.md](CONTRIBUTING.md) first: **do not upload raw private evidence, saves, Steam identities or crash dumps.**

## Credits and legal notice

- [Co-op Anything](https://github.com/cranebeaker/coop-anything), by cranebeaker and contributors, provides the research workflow and playbooks.
- [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS) provides Unreal Engine modding facilities; current development uses the pinned v3.0.1 loader.

This is an unofficial fan project, not affiliated with or endorsed by the game's developers, publishers or rights holders. SpongeBob and the original game remain the property of their respective owners. No original game assets are distributed here.

The exported packages' existing [MIT license](LICENSE) and attribution are retained. See [third-party notices](docs/THIRD_PARTY.md). This does not license the game, its assets or external dependencies; any future binary distribution needs a separate review.

---

<a id="russian"></a>

# Русский

## SpongeBob Story Co-op

Экспериментальный онлайн-кооператив для **SpongeBob SquarePants: Battle for Bikini Bottom – Rehydrated (2020)**.

> **Это сырая, незавершённая разработка, а не готовый мод для прохождения.**
> Полноценный сюжетный кооператив ещё не реализован. Есть проблемы подключения, микрофризы, ошибки ввода и непроверенные сценарии завершения. Пакеты можно собрать локально по инструкции; Developer Alpha пока не готова.

[English](#spongebob-story-co-op) · **[Сборка и установка](docs/BUILDING.ru.md)** · [Команды запуска](docs/RUNNING.ru.md) · [Статус проверок](docs/STATUS.md) · [Известные проблемы](KNOWN_ISSUES.md) · [План разработки](ROADMAP.md)

## Цель

Два игрока на двух отдельных Windows-ПК: собственные персонажи, управление и камеры. Хост одновременно является авторитетным сервером. Используются штатные сетевые механизмы Unreal Engine и Steam. Это не split-screen и не Parsec; каждому игроку нужна своя лицензионная копия и Steam-аккаунт.

## Что уже проверяли

В предыдущих тестовых сборках подтверждены Steam Host/Join, независимое движение и камеры, отключение клиента с сохранением работы хоста и повторное подключение к тому же хосту. Проверки в основном ограничены SpongeBobHouse.

Эти результаты относятся к конкретным старым сборкам. **Новый HostContext-v1 ещё не прошёл полноценную двухкомпьютерную приёмку:** проверка удалённого контроллера остановила хост до завершения подключения. Локальные наблюдения плавности обнадёживают, но окончательное исправление микрофризов не доказано.

Историческая строгая приёмка M2b остаётся **24/25**. Полная очистка нативных ресурсов движка не подтверждена; принятые ограничения жизненного цикла сохраняются.

## Чего пока нет

- Общего сюжетного прогресса, валюты, предметов, открытых дверей и кооперативных сохранений.
- Подтверждённых совместных переходов по кампании и совместимости большинства уровней и боссов.
- Готового установщика, поддерживаемой публичной сборки или даты релиза.

В репозитории опубликованы **экспериментальные исходники** Lua, C++ и Python: [кандидат хоста и клиент Minimal-v9](runtimes/). Это не готовый установочный пакет: DLL, игровые файлы и манифесты развёртывания не включены. Клонирование репозитория не устанавливает мод.

[Структура исходников, офлайн-тесты и ограничения сборки](docs/SOURCE.md). Сборка полных локальных пакетов проверена офлайн; их работа внутри игры отдельно не подтверждена. [Пошаговая сборка и установка](docs/BUILDING.ru.md).

## Быстрый старт для разработчика

Для офлайн-проверок нужны Windows и установленный 64-битный Python 3.12+. Игра, Steam и нативные DLL для них не нужны.

```powershell
git clone https://github.com/THRuder06/spongebob-story-coop.git
Set-Location .\spongebob-story-coop
py -3 -B .\tools\test_offline.py
if ($LASTEXITCODE -ne 0) { throw 'Проверки не прошли; сохраните вывод' }
```

В опубликованном экспорте прошёл 61 Python-тест. Это не проверка работы кооператива в игре. Подробности, отдельные тесты, справка CLI, условия игрового запуска и безопасная остановка — в **[инструкции](docs/RUNNING.ru.md)**.

## Структура

| Папка | Содержимое |
|---|---|
| `runtimes/host-context-error-cleanup-v1/` | Экспериментальный хост; исправление fatal cleanup пока проверено только офлайн |
| `runtimes/minimal-v9-client/` | Сохранённый клиент Minimal-v9 |
| `payload/` внутри профилей | Lua-скрипты UE4SS и конфигурация |
| `native/`, `source/` внутри профилей | C++-мосты и тесты |
| `tools/` | Общий запуск офлайн-тестов |
| `docs/` | Архитектура, статус, ограничения и инструкции |

Обычные `.lua` из `payload` работают в среде UE4SS: запускать их напрямую как самостоятельные Lua-программы нельзя. `runtime.py` требует полного тестового пакета; отсутствующие DLL или `manifest.json` нельзя заменять обходными заглушками.

## Известная проблема мыши

После **ESC → ЛКМ в меню → ESC** камера иногда перестаёт свободно вращаться. По наблюдению тестировщика, повторный ЛКМ после закрытия меню возвращает управление. Это временный обход, а не подтверждённое исправление.

## Обратная связь

Укажите точную сборку, ПК хоста или клиента и последовательность действий. Не публикуйте сырые журналы, дампы, сохранения, Steam ID и файлы приглашений. Подробнее: [правила участия](CONTRIBUTING.md).

Проект неофициальный и не связан с правообладателями игры. Сохранена существующая [MIT-лицензия](LICENSE) экспортированных пакетов; она не распространяется на игровые материалы и внешние зависимости. Игровые файлы не распространяются. Благодарности и ссылки на используемые проекты — в [основном README](README.md).
