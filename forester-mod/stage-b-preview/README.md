# SUG_Forester Stage B

В этой папке 21 обработанный фрагмент для прослушивания, отдельный `config.cpp` и рецепт нарезки. Штатная сборка и тестовый архив берут звуки из `PBO/SUG_Forester_Sounds`. Stage B в игру пока не подключён.

- `sounds/engine/` содержит холостой ход, пять диапазонов под газом, четыре при сбросе газа, запуск, остановку и два кандидата звука турбины. Для верхнего диапазона при сбросе газа в конфиге оставлен ванильный `CivilianSedan_Engine_Offload_Ext_Rpm5_SoundSet`.
- `sounds/body/` содержит открытие и закрытие боковой двери и багажника, закрытие капота и два варианта сигнала. В черновом конфиге есть соответствующие `SoundSet`. Для их проигрывания понадобится отдельно подключить события машины.
- Исходники — публичные HQ MP3-превью Freesound. В `cuts.json` указаны ссылки на карточки и превью, лицензии и SHA-256 скачанных файлов. Выход — Ogg Vorbis, моно, 44,1 кГц. Для лупов сделан кроссфейд, моторные лупы приведены к целевым оборотам.

Обороты оценены по гармоникам записи. Верхние диапазоны и сброс газа нарезаны из коротких участков разгона и замедления. Переходы, повторяемость, баланс слоёв и совпадение с событиями нужно проверить на слух в DayZ. Спул, сброс турбины и остановка двигателя остаются кандидатами до проверки на слух.

## Проверка и повторная нарезка

Команды запускаются из корня репозитория.

```sh
python3 -I forester-mod/scripts/sound-tools/check_sounds.py forester-mod/stage-b-preview
python3 -I forester-mod/scripts/sound-tools/make_loops.py batch \
  forester-mod/stage-b-preview/cuts.json --src-dir /path/to/local-previews \
  --out-root /path/to/preview-output
```

В `--src-dir` имена файлов должны совпадать с `source` в `cuts.json`. Для нарезки нужны `ffmpeg` и `ffprobe`.

## Авторы и лицензии

Лицензии сверены по карточкам Freesound. Все звуки обрезаны и преобразованы в Vorbis, уровни скорректированы. Зацикливание и изменение тона указаны для использованных фрагментов.

| Фрагменты | Автор и запись | Лицензия и обработка |
| --- | --- | --- |
| Rpm2–5 | MilanKovanda, «Subaru Impreza STI start from idling» | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), зацикливание и изменение тона. [Запись](https://freesound.org/s/625585/) |
| Открытие и закрытие боковой двери | iainmccurdy, «Car Door Open/Close (exterior perspective)» | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Запись](https://freesound.org/s/643122/) |
| Закрытие капота | iainmccurdy, «Car Bonnet (hood) Open/Close (exterior perspective)» | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Запись](https://freesound.org/s/643124/) |
| Сигнал | iainmccurdy, «Car Horn (3 blasts: medium, short, long)» | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), длинный вариант зациклен. [Запись](https://freesound.org/s/643125/) |
| Rpm0 и запуск | t33kno, «subaru impreza start up-idle-launch limiter.wav» | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), Rpm0 зациклен и приведён к 900 об/мин. [Запись](https://freesound.org/s/369797/) |
| Rpm1 | mario1298, «driving_a_car_subaru_forester_1989.wav» | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), зацикливание и изменение тона. [Запись](https://freesound.org/s/181235/) |
| Offload Rpm1–4 и остановка | ulose2piranha, «WRX - Exhaust sounds» | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), диапазоны Offload зациклены и приведены к целевым оборотам. [Запись](https://freesound.org/s/273334/) |
| Кандидаты спула и сброса турбины | EwanPenman11, «Turbo Spooling and Blow Off.WAV» | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), спул зациклен. [Запись](https://freesound.org/s/659544/) |
| Багажник | jedspear, «Opening car hatchback door inside garage (2003 Subaru Forester)» и «Shutting car hatchback door inside garage (2003 Subaru Forester)» | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). [Открытие](https://freesound.org/s/322922/) · [Закрытие](https://freesound.org/s/322923/) |
