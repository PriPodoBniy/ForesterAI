# Исследование: звуки, звуковая система DayZ, характеристики SF5, референсы

Собрано 2026-11-19 агентом поиска. Ничего не скачано: скачивать только с согласия.
CC-BY = нужна атрибуция автора. CC0 = можно без атрибуции.

## Главный вывод
Живые записи оппозитника Subaru под свободной лицензией есть, но готовых бесшовных лупов по оборотам (Rpm0–Rpm5) нет.
Бесплатный путь: нарезать лупы из устойчивых участков 273334 (EJ205 турбо), 625702, 181240, выровнять по тону и перекрыть через `rpm factor[]`.
Платная альтернатива: Sonniss / Pole Position "Subaru Impreza WRX" ($119, constant RPM). Перед покупкой проверить, разрешает ли лицензия использование в моде.

## Топ-10 к скачиванию
1. WRX Exhaust (CC0): https://freesound.org/people/ulose2piranha/sounds/273334/ — холостой, перегазовки, спул
2. STI idling (CC-BY 4.0, MilanKovanda): https://freesound.org/people/MilanKovanda/sounds/625702/ — луп холостого
3. Impreza start/idle/limiter (CC0): https://freesound.org/people/t33kno/sounds/369797/ — запуск, отсечка
4. 1991 Liberty start (CC-BY 4.0, digifishmusic): https://freesound.org/people/digifishmusic/sounds/21764/
5. mario1298 boxer (CC0): https://freesound.org/people/mario1298/sounds/181240/ , https://freesound.org/people/mario1298/sounds/181235/ — длинные участки под лупы средних оборотов
6. Turbo spool + BOV (CC0): https://freesound.org/people/EwanPenman11/sounds/659544/ (с доплером)
7. Subaru Justy (CC-BY 4.0, iainmccurdy): дверь https://freesound.org/people/iainmccurdy/sounds/643122/ , капот https://freesound.org/people/iainmccurdy/sounds/643124/ , сигнал https://freesound.org/people/iainmccurdy/sounds/643125/
8. Forester hatch shut (CC0): https://freesound.org/people/jedspear/sounds/322923/ (открытие: 322922)
9. Шины (CC0): https://freesound.org/people/audible-edge/sounds/71736/ ; удар (CC0): https://freesound.org/people/magnuswaker/sounds/592388/ ; поворотник (CC0): https://freesound.org/people/MPierluissi/sounds/446322/
10. Переключения МКПП (CC0): https://freesound.org/people/Mihacappy/sounds/871568/

Не брать: oyunbozan 71166 (Sampling+), Debsound 449893 (CC-BY-NC).
Другое: Ykropiw 397351 (CC0, MP3), Gmoney25 419737 (CC0, Outback салон), Tom_Kaszuba 825222 (CC-BY, FB25, 474 МБ), PlutoniumSounds 751264 (CC0, салон), kougloff 117558 / greatsoundstube 629324 (CC0, рычаг КПП), iainmccurdy 643121/643123/643127 (CC-BY: дверь изнутри, багажник, стеклоподъёмник), Nox_Sound 558146 (CC0, дверь).

## Звуковая система DayZ (кратко)
- `CfgSoundShaders` (samples без расширения → .ogg, volume/frequency выражения, range) + `CfgSoundSets` (soundShaders, volumeFactor, spatial, loop, volumeCurve).
- В классе машины `class Sounds { thrust; thrustTurbo; thrustGentle; thrustSmoothCoef; camposSmoothCoef; soundSetsFilter[]; soundSetsInt[]; }`.
- Контроллеры: `rpm`, `engineOn`, `campos`, `doors`, `thrust`, `speed`. Контроллера `load` нет.
- Лупы Rpm0..Rpm5 + Offload; тон `(rpm max RPM_REC)/RPM_REC`; кроссфейд `(rpm factor[a,b]) * (rpm factor[d,c])`.
- Формат: .ogg 44.1 кГц, моно для 3D, Vorbis q5–7, лупы без фейдов.
- Ссылки: https://stardz-team.github.io/DayZ-Modding-Wiki/en/04-file-formats/04-audio , https://stardz-team.github.io/DayZ-Modding-Wiki/en/08-tutorials/10-vehicle-mod , https://dayzexplorer.zeroy.com/car_8c.html , https://community.bistudio.com/wiki/DayZ:Vehicle_Configuration (открывать в браузере).
- Образец (без лицензии, не копировать): https://raw.githubusercontent.com/salutesh/DayZ-Expansion-Scripts/experimental/DayZExpansion/Vehicles/Ground/UAZ/config.cpp

## Характеристики SF5 S/tb (JDM)
| Параметр | Значение |
|---|---|
| Мотор | EJ20G (97–98), EJ205 (с 2000), 1994 см³, турбо |
| Мощность/момент | 97–98: 250 PS @6250, 306 Нм @4000; с 09.1998: 240 PS @6000, 309 Нм @4000 |
| КПП 5MT | 3.454 / 1.947 / 1.366 / 0.972 / 0.738; R 3.416 (позже 3.333) |
| Главная пара | 4.444 |
| Масса | 1350 кг (5MT 97–98), 1410 кг (GF-SF5); полная 1625 кг |
| Габариты | 4450×1735×1580, база 2525, колея 1475/1455 |
| Клиренс | 200 мм |
| Шины | 215/60R16, диск 16×6.5JJ ET48 |
| Бак | 60 л |
| Радиус разворота | 5.4 м |
| Привод 5MT | VCD: центральный диф с вискомуфтой, ~50:50 |
| Отсечка | в источниках не найдена (ориентир 6500–7000, не проверено) |

Источники: https://legacypic.uk/car/specs.php?id=824 , https://www.goo-net-exchange.com/catalog/SUBARU__FORESTER/4501805 , https://www.goo-net-exchange.com/catalog/SUBARU__FORESTER/4502401 , https://www.kurumaerabi.com/catalog/subaru/14684/fmc001/54697/

## Референсы для текстур
- Цвета 97–98 S/tb: 406 Light Silver Met., 47A Black Diamond Pearl, двухцветные с 49B Slate Grey (6W2, 8W5, 8W6, 8W7), 51E Pure White.
- Цвета 2000–01: 01G Premium Silver, 08K Sedona Red, 0L3, 0T9, 47A, 51E.
- Фото: https://commons.wikimedia.org/wiki/Category:Subaru_Forester_(SF,_1997) , https://commons.wikimedia.org/wiki/Category:Subaru_Forester_(SF,_2000)

## Товарные знаки
SUBARU и эмблема с Плеядами — товарные знаки SUBARU Corporation. Для публичного мода безопаснее:
убрать или заменить эмблемы, не ставить SUBARU/Forester в название мода (или писать «inspired by»), добавить дисклеймер о непричастности Subaru.
Steam Workshop снимает моды по жалобе правообладателя. Это не юридическая консультация.

## Атрибуция (если брать CC-BY)
MilanKovanda, iainmccurdy, digifishmusic, Tom_Kaszuba, j_soundeffects.
