# Son test

Eşik 0.05. Köşeli parantez içi: %95 güven aralığı.

## Test seti, 250 örnek

| ölçü | 3 tohumun ortalaması | yayınlanacak model | INT8 |
|---|---|---|---|
| micro F1 ↑ | 0.980 ± 0.004 | 0.984 [0.973, 0.993] | 0.981 [0.969, 0.992] |
| karakter maskeleme recall ↑ | 0.997 ± 0.001 | 0.998 [0.995, 1.000] | 0.998 [0.995, 1.000] |
| belge sızıntı oranı ↓ | 0.025 ± 0.007 | 0.017 [0.000, 0.038] | 0.017 [0.000, 0.038] |

## Test seti, kurallar yazılırken görülmemiş 130 örnek

| ölçü | 3 tohumun ortalaması | yayınlanacak model | INT8 |
|---|---|---|---|
| micro F1 ↑ | 0.990 ± 0.005 | 0.996 [0.986, 1.000] | 0.992 [0.978, 1.000] |
| karakter maskeleme recall ↑ | 0.999 ± 0.001 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] |
| belge sızıntı oranı ↓ | 0.004 ± 0.007 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |

## Konuşma testi

| ölçü | 3 tohumun ortalaması | yayınlanacak model | INT8 |
|---|---|---|---|
| tam yakalama, yazı modu ↑ | 0.803 ± 0.004 | 0.807 [0.762, 0.849] | 0.804 [0.760, 0.846] |
| tam yakalama, konuşma modu ↑ | 0.919 ± 0.006 | 0.923 [0.895, 0.950] | 0.920 [0.893, 0.948] |

## DialogPII, saklanan yarı

| ölçü | 3 tohumun ortalaması | yayınlanacak model | INT8 |
|---|---|---|---|
| tam maskelenen, yazılı ↑ | 0.911 ± 0.009 | 0.901 [0.879, 0.923] | 0.902 [0.881, 0.923] |
| tam maskelenen, konuşma dökümü, yazı modu ↑ | 0.829 ± 0.008 | 0.823 [0.794, 0.853] | 0.824 [0.794, 0.855] |
| tam maskelenen, konuşma dökümü, konuşma modu ↑ | 0.847 ± 0.008 | 0.841 [0.812, 0.871] | 0.842 [0.811, 0.872] |

## 250 örnek, yayınlanacak model

| metrik | değer | %95 GA |
|---|---|---|
| micro F1 (tam) | 0.984 | [0.973, 0.993] |
| micro F1 (örtüşme) | 0.984 | [0.973, 0.993] |
| tür bağımsız F1 | 0.984 | [0.973, 0.993] |
| karakter maskeleme recall | 0.998 | [0.995, 1.000] |
| belge sızıntı oranı | 0.017 | [0.000, 0.038] |

| tür | P | R | F1 | destek |
|---|---|---|---|---|
| KISI | 1.00 | 0.99 | 1.00 | 184 |
| KURUM | 0.88 | 1.00 | 0.94 | 73 |
| TELEFON | 1.00 | 1.00 | 1.00 | 33 |
| ADRES | 0.97 | 1.00 | 0.98 | 28 |
| EPOSTA | 1.00 | 1.00 | 1.00 | 26 |
| TCKN | 1.00 | 1.00 | 1.00 | 23 |
| IBAN | 1.00 | 0.95 | 0.97 | 20 |
| DOGUM_TARIHI | 1.00 | 1.00 | 1.00 | 14 |
| PLAKA | 1.00 | 1.00 | 1.00 | 14 |
| KART | 1.00 | 0.86 | 0.92 | 7 |
| VKN | 1.00 | 1.00 | 1.00 | 7 |
| PASAPORT | 1.00 | 1.00 | 1.00 | 5 |
| IP | 1.00 | 1.00 | 1.00 | 4 |

## kurallar yazılırken görülmemiş 130 örnek, yayınlanacak model

| metrik | değer | %95 GA |
|---|---|---|
| micro F1 (tam) | 0.996 | [0.986, 1.000] |
| micro F1 (örtüşme) | 0.996 | [0.986, 1.000] |
| tür bağımsız F1 | 0.996 | [0.986, 1.000] |
| karakter maskeleme recall | 1.000 | [1.000, 1.000] |
| belge sızıntı oranı | 0.000 | [0.000, 0.000] |

| tür | P | R | F1 | destek |
|---|---|---|---|---|
| KISI | 1.00 | 1.00 | 1.00 | 95 |
| KURUM | 0.96 | 1.00 | 0.98 | 52 |
| EPOSTA | 1.00 | 1.00 | 1.00 | 19 |
| TELEFON | 1.00 | 1.00 | 1.00 | 15 |
| IBAN | 1.00 | 1.00 | 1.00 | 14 |
| TCKN | 1.00 | 1.00 | 1.00 | 9 |
| PLAKA | 1.00 | 1.00 | 1.00 | 9 |
| ADRES | 1.00 | 1.00 | 1.00 | 9 |
| DOGUM_TARIHI | 1.00 | 1.00 | 1.00 | 8 |
| VKN | 1.00 | 1.00 | 1.00 | 4 |
| KART | 1.00 | 1.00 | 1.00 | 3 |
| PASAPORT | 1.00 | 1.00 | 1.00 | 3 |
| IP | 1.00 | 1.00 | 1.00 | 1 |

## konuşma testi, yazı modu, yayınlanacak model: 208 kayıt

tam yakalama: 0.807 [0.762, 0.849] · fazladan işaret: 29
telefon: 0.731 · temiz: 0.876

| tür | tam yakalama | tam | kısmi | kaçan | yazılmamış |
|---|---|---|---|---|---|
| KISI | 0.95 | 146 | 1 | 6 | 2 |
| KURUM | 0.93 | 52 | 2 | 2 | 0 |
| TELEFON | 0.57 | 17 | 0 | 13 | 0 |
| ADRES | 1.00 | 22 | 0 | 0 | 0 |
| EPOSTA | 0.21 | 4 | 5 | 10 | 2 |
| TCKN | 0.78 | 14 | 0 | 4 | 1 |
| IBAN | 0.56 | 9 | 1 | 6 | 0 |
| DOGUM_TARIHI | 0.83 | 10 | 2 | 0 | 0 |
| PLAKA | 0.25 | 3 | 1 | 8 | 0 |
| KART | 0.40 | 2 | 0 | 3 | 0 |
| IP | 0.67 | 2 | 1 | 0 | 0 |
| PASAPORT | 0.67 | 2 | 0 | 1 | 0 |
| VKN | 0.33 | 1 | 0 | 2 | 0 |

## konuşma testi, konuşma modu, yayınlanacak model: 208 kayıt

tam yakalama: 0.923 [0.895, 0.950] · fazladan işaret: 32
telefon: 0.892 · temiz: 0.951

| tür | tam yakalama | tam | kısmi | kaçan | yazılmamış |
|---|---|---|---|---|---|
| KISI | 0.95 | 146 | 1 | 6 | 2 |
| KURUM | 0.93 | 52 | 2 | 2 | 0 |
| TELEFON | 0.83 | 25 | 0 | 5 | 0 |
| ADRES | 1.00 | 22 | 0 | 0 | 0 |
| EPOSTA | 0.79 | 15 | 3 | 1 | 2 |
| TCKN | 0.94 | 17 | 0 | 1 | 1 |
| IBAN | 0.94 | 15 | 0 | 1 | 0 |
| DOGUM_TARIHI | 0.83 | 10 | 2 | 0 | 0 |
| PLAKA | 0.92 | 11 | 0 | 1 | 0 |
| KART | 1.00 | 5 | 0 | 0 | 0 |
| IP | 0.67 | 2 | 1 | 0 | 0 |
| PASAPORT | 0.67 | 2 | 0 | 1 | 0 |
| VKN | 1.00 | 3 | 0 | 0 | 0 |

## DialogPII final, yazılı, yayınlanacak model: 75 diyalog, 1567 konuşma sırası

tam maskelenen: **0.901** [0.879, 0.923]
fazladan işaret: 1000 kelimede 0.7 (KURUM 17, KISI 7, ADRES 1)
senaryolar: aidashboard 0.96, anamnesis 0.95, billing 0.90, carinsurance 0.87, grouptherapy 0.94, police 0.80, therapy 0.92, triage 0.86

| tür | tam maskelenen | tam | kısmi | kaçan |
|---|---|---|---|---|
| KISI | 0.98 | 758 | 2 | 16 |
| KURUM | 0.79 | 224 | 15 | 43 |
| ADRES | 0.69 | 60 | 7 | 20 |
| EPOSTA | 0.83 | 45 | 4 | 5 |
| TELEFON | 0.69 | 20 | 0 | 9 |
| CODE (toplama dahil değil) | 0.24 | 26 | 1 | 83 |

## DialogPII final, konuşma dökümü, yazı modu, yayınlanacak model: 75 diyalog, 1502 konuşma sırası

tam maskelenen: **0.823** [0.794, 0.853]
fazladan işaret: 1000 kelimede 0.9 (KURUM 20, KISI 14)
senaryolar: aidashboard 0.87, anamnesis 0.94, billing 0.81, carinsurance 0.73, grouptherapy 0.94, police 0.71, therapy 0.83, triage 0.86

| tür | tam maskelenen | tam | kısmi | kaçan |
|---|---|---|---|---|
| KISI | 0.94 | 717 | 5 | 44 |
| KURUM | 0.67 | 184 | 26 | 64 |
| ADRES | 0.71 | 63 | 2 | 24 |
| EPOSTA | 0.14 | 6 | 4 | 32 |
| TELEFON | 0.61 | 19 | 0 | 12 |
| CODE (toplama dahil değil) | 0.17 | 17 | 5 | 78 |

## DialogPII final, konuşma dökümü, konuşma modu, yayınlanacak model: 75 diyalog, 1502 konuşma sırası

tam maskelenen: **0.841** [0.812, 0.871]
fazladan işaret: 1000 kelimede 0.9 (KURUM 20, KISI 14)
senaryolar: aidashboard 0.87, anamnesis 0.94, billing 0.84, carinsurance 0.80, grouptherapy 0.94, police 0.72, therapy 0.83, triage 0.86

| tür | tam maskelenen | tam | kısmi | kaçan |
|---|---|---|---|---|
| KISI | 0.94 | 717 | 5 | 44 |
| KURUM | 0.67 | 184 | 26 | 64 |
| ADRES | 0.71 | 63 | 2 | 24 |
| EPOSTA | 0.62 | 26 | 2 | 14 |
| TELEFON | 0.68 | 21 | 0 | 10 |
| CODE (toplama dahil değil) | 0.23 | 23 | 6 | 71 |
