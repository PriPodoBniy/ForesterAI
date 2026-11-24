# Звук SUG_Forester: план Stage B (свои записи Subaru)

Статус: **подготовлено отдельно от мода.** В [`stage-b-preview/`](../stage-b-preview/README.md) лежат 21 фрагмент
из согласованных записей CC0/CC BY 4.0, рецепт нарезки, атрибуция и отдельный конфиг. Штатная сборка по-прежнему
использует Stage A (ванильные звуки Olga через отдельный PBO). Ниже сохранён исходный план Stage B.

## 1. Источники (из `docs/research-sounds-specs.md`)

Лицензии взяты из исследования. Перепроверить их отсюда не удалось: freesound.org отдаёт 403 агентскому прокси.
**Перед использованием открыть страницу каждого звука и сверить лицензию.** Для скачивания оригинала freesound
требует вход в аккаунт, поэтому качать, скорее всего, придётся владельцу руками.

| ID | Автор | Лицензия | Что берём | Во что превращается |
|---|---|---|---|---|
| [273334](https://freesound.org/people/ulose2piranha/sounds/273334/) | ulose2piranha | CC0 | WRX (EJ205 турбо), выхлоп: холостой, перегазовки, спул | Rpm3, Rpm4, Offload Rpm1–5, запас для Rpm0 / спула / BOV |
| [625702](https://freesound.org/people/MilanKovanda/sounds/625702/) | MilanKovanda | CC-BY 4.0 | STI, холостой | **Rpm0** (луп холостого), запас для stop |
| [369797](https://freesound.org/people/t33kno/sounds/369797/) | t33kno | CC0 | Impreza: запуск, холостой, отсечка | **start**, Rpm5, stop (если есть глушение) |
| [21764](https://freesound.org/people/digifishmusic/sounds/21764/) | digifishmusic | CC-BY 4.0 | 1991 Liberty, запуск | запасной start |
| [181240](https://freesound.org/people/mario1298/sounds/181240/) | mario1298 | CC0 | оппозитник, длинные ровные участки | **Rpm1, Rpm2** |
| [181235](https://freesound.org/people/mario1298/sounds/181235/) | mario1298 | CC0 | то же | запас для Rpm1–3 и Offload |
| [659544](https://freesound.org/people/EwanPenman11/sounds/659544/) | EwanPenman11 | CC0 | спул + BOV (есть доплер) | **turbo_spool** (луп), **turbo_bov** (one-shot) |
| [643122](https://freesound.org/people/iainmccurdy/sounds/643122/) | iainmccurdy | CC-BY 4.0 | Subaru Justy, дверь | **door_open, door_close** |
| [643124](https://freesound.org/people/iainmccurdy/sounds/643124/) | iainmccurdy | CC-BY 4.0 | Justy, капот | **hood_close** |
| [643125](https://freesound.org/people/iainmccurdy/sounds/643125/) | iainmccurdy | CC-BY 4.0 | Justy, сигнал | **horn_loop, horn_short** |
| [322922](https://freesound.org/people/jedspear/sounds/322922/) | jedspear | CC0 | Forester, багажник открытие | **trunk_open** |
| [322923](https://freesound.org/people/jedspear/sounds/322923/) | jedspear | CC0 | Forester, багажник закрытие | **trunk_close** |
| [558146](https://freesound.org/people/Nox_Sound/sounds/558146/) | Nox_Sound | CC0 | дверь | запас для дверей без атрибуции |
| 643123 | iainmccurdy | CC-BY 4.0 | Justy, багажник | запас для trunk |

Не берём: oyunbozan 71166 (Sampling+), Debsound 449893 (CC-BY-NC). Шины (audible-edge 71736, CC0) не нужны:
ванильные шины Olga из Stage A остаются. Переключения КПП (Mihacappy 871568) и поворотник отложены:
для них нет подтверждённого способа проигрывания в DayZ.

**Вариант «только CC0»** (без атрибуции): Rpm0 из 273334 вместо 625702, двери из 558146, багажник 322922/322923,
капот и сигнал остаются ванильными (CC0-замены в исследовании нет).

## 2. Целевые файлы

Все в `PBO/SUG_Forester_Sounds/sounds/`, Vorbis q6, моно, 44.1 кГц, без фейдов у лупов. В config путь без `.ogg`:
`SUG_Forester_Sounds\sounds\engine\sug_forester_engine_rpm0`.

| Файл | Тип | Тон записи (RPM_REC) | Слышен в диапазоне, об/мин |
|---|---|---|---|
| engine/sug_forester_engine_rpm0.ogg | луп, всегда | 900 | холостой → до 1700 |
| engine/sug_forester_engine_rpm1.ogg | луп, под нагрузкой | 1800 | 1200–2700 |
| engine/sug_forester_engine_rpm2.ogg | луп, под нагрузкой | 2800 | 2100–3800 |
| engine/sug_forester_engine_rpm3.ogg | луп, под нагрузкой | 3900 | 3100–5000 |
| engine/sug_forester_engine_rpm4.ogg | луп, под нагрузкой | 5100 | 4300–6200 |
| engine/sug_forester_engine_rpm5.ogg | луп, под нагрузкой | 6300 | 5500 → отсечка |
| engine/sug_forester_engine_offload_rpm1..5.ogg | лупы, сброс газа | как Rpm1..5 | как Rpm1..5 |
| engine/sug_forester_turbo_spool.ogg | луп, слой поверх | — (тон из конфига) | газ > 50 %, от 2800 |
| engine/sug_forester_engine_start.ogg | one-shot | — | — |
| engine/sug_forester_engine_stop.ogg | one-shot | — | — |
| engine/sug_forester_turbo_bov.ogg | one-shot | — | нужен скриптовый хук |
| body/sug_forester_door_open.ogg, door_close.ogg | one-shot | — | — |
| body/sug_forester_hood_close.ogg | one-shot | — | нужен скриптовый хук |
| body/sug_forester_trunk_open.ogg, trunk_close.ogg | one-shot | — | нужен скриптовый хук |
| body/sug_forester_horn_loop.ogg | луп | — | длинный сигнал |
| body/sug_forester_horn_short.ogg | one-shot | — | короткий сигнал |

Диапазоны оборотов привязаны к движку из gameplay-конфига: `rpmIdle=900`, `rpmRedline=6800`, кривая момента до 7200.
Если gameplay поменяет обороты, поменять RPM_REC и окна в `stageB_draft.hpp.txt` и `target_rpm` в манифесте.

## 3. Точки реза (определить на слух)

Все `start`/`dur`/`src_rpm` в `scripts/sound-tools/loops_manifest.json` сейчас `null`: без файлов их не определить.
Как заполнять:

1. Открыть исходник (Audacity), найти участок **ровных** оборотов ≥ 2.5 с (для лупа) без переключений, ветра, голосов.
2. `python -I make_loops.py rpm ИСХОДНИК --start S --dur 1.5` — оценка оборотов по частоте вспышек
   (4 цилиндра: f = об/мин / 60 × 2). У оппозитника сильная «полупорядковая» гармоника, оценка может врать вдвое:
   сверять на слух / по тахометру в видео. Записать в `src_rpm`.
3. `start`, `dur` (секунды исходника). Луп получается на `xfade` (0.25 с) короче окна после смены тона.
4. Тон приводится к `target_rpm` пересэмплированием (как скорость ленты): чем ближе `src_rpm` к `target_rpm`,
   тем естественнее. Сдвиг больше ±25 % слышен как «мультяшность», тогда искать другой участок.
5. Для доплера в 659544 брать кусок, где машина стоит или звук ровный по тону.

## 4. Инструмент

`scripts/sound-tools/make_loops.py` (stdlib + ffmpeg/ffprobe из PATH, переменные `FFMPEG`/`FFPROBE`):

```
python -I make_loops.py selftest                       # синтетика, 9 проверок, ничего не оставляет
python -I make_loops.py rpm  src.wav --start 12.0 --dur 1.5
python -I make_loops.py loop src.wav out.ogg --start 12.0 --dur 3.0 --src-rpm 3700 --target-rpm 3900 --snap
python -I make_loops.py oneshot src.wav door.ogg --start 0.4 --dur 1.2
python -I make_loops.py batch loops_manifest.json --src-dir D:\ForesterAI\sound-src
python -I make_loops.py info out.ogg
```

Луп: окно → моно 44.1 кГц → (смена тона) → хвост 0.25 с equal-power кроссфейдом в голову → `--snap` обрезает
до целого числа периодов вспышек → громкость простым усилением до −16 LUFS (true peak ≤ −1 dBTP, замер
ffmpeg loudnorm) → Vorbis q6. Простое усиление, а не динамическая нормализация, чтобы не испортить шов.

## 5. Активация (после согласия и нарезки)

1. Исходники держать **вне репозитория** (например `D:\ForesterAI\sound-src\`), в репо только готовые `.ogg`.
2. Заполнить манифест, `make_loops.py batch ...`, прослушать каждый луп в плеере с повтором (щелчки на шве?).
3. `stageB_draft.hpp.txt` → переименовать в `stageB.hpp`; в `config.cpp` перед `class CfgVehicles` добавить
   `#include "stageB.hpp"`; в `soundSetsFilter[]` заменить строки `CivilianSedan_Engine_(Offload_)Ext_RpmN_SoundSet`
   на `SUG_Forester_Engine_(Offload_)Ext_RpmN_SoundSet` и добавить `SUG_Forester_Turbo_Spool_SoundSet`.
   Шины / дождь / сломанный мотор остаются ванильными.
4. `python -I scripts/sound-tools/check_sounds.py` → `RESULT: OK`, 0 missing (проверка раскрывает `#include`).
   Это проверено на синтетике: полная активация на копии с 22 синтетическими ogg проходит, удаление любого ogg даёт ERROR.
5. `scripts/build_sounds.ps1`, затем `scripts/run_cycle.ps1 -SkipAssets`, слушать в DayZDiag.
6. Скрипт (владелец gameplay, `SUG_Forester.c`): заменить имена start/stop/door/horn на `SUG_Forester_*_SoundSet`
   (список в конце `stageB_draft.hpp.txt`). Капот, багажник, BOV требуют новых хуков: сначала найти,
   какие события CarScript для этого есть в ванили (`// TODO verify`), выдуманных методов не писать.
7. Атрибуция (ниже) в README мода и в описание Workshop (поток release).

## 6. Атрибуция (обязательна для CC-BY 4.0)

Формат (CC BY 4.0 требует автора, название, ссылку, лицензию и пометку об изменениях):

```
Engine idle: "<название со страницы>" by MilanKovanda, https://freesound.org/s/625702/, CC BY 4.0, cut/looped/pitch-shifted
Door, hood, horn: "<названия>" by iainmccurdy, https://freesound.org/s/643122/ /643124/ /643125/, CC BY 4.0, edited
Engine start (если взят 21764): "<название>" by digifishmusic, https://freesound.org/s/21764/, CC BY 4.0, edited
CC0 (атрибуция не обязательна, но вежливо): ulose2piranha, t33kno, mario1298, EwanPenman11, jedspear, Nox_Sound
```

Названия звуков вписать со страниц при скачивании (сейчас страницы недоступны агенту).
