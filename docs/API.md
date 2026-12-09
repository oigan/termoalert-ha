# API reference

Endpoints this integration calls on the CMTEB TermoAlert service.

- **Base URL:** `https://avarii-api.cmteb.ro/api/`
- **Auth:** the service API key in the `apikey` header. Without it the service
  returns `401`. Server is ASP.NET Core.

## `GET indicatori/live` — city-wide status
```json
{
  "totalImobile": 9215, "totalPuncteTermice": 1071, "totalAvarii": 16,
  "numarImobileDeficitare": 3481,
  "numarImobileDeficitareACC": 0, "numarImobileDeficitareINC": 3351,
  "numarImobileDeficitareACCINC": 130,
  "numarImobileOprite": 2,
  "numarImobileOpriteACC": 0, "numarImobileOpriteINC": 0,
  "numarImobileOpriteACCINC": 2,
  "indicatorImobileDeficitare": 62.22, "indicatorImobileOprite": 99.97
}
```
- deficit % = `numarImobileDeficitare / totalImobile * 100`
- hot water / heating / both breakdown = `...ACC / ...INC / ...ACCINC` over total
- shut-off % = `numarImobileOprite / totalImobile * 100`
- normal operation % = `indicatorImobileDeficitare`

## `GET avarii/app/` — all outages (full detail)
```json
[{
  "id": "uuid", "sector": 2, "descriere": "…", "tip": "Deficienta ACC/INC",
  "termenEstimat": null, "dataIncepere": "2026-12-08T21:00:00",
  "specificatiiExtra": null, "rezolvata": false,
  "puncteAvariate": [
    { "id": "uuid", "denumire": "8 Doamna Ghica ",
      "straziAfectate": [ { "numeStrada": "Str Pâncota", "descriere": "bl.11, 12" } ] }
  ]
}]
```

## `GET avarii/app/sector/{1..6}` — outages per sector
Same object, with `"numarBlocuriAfectate": 66` instead of `puncteAvariate`.

## `GET avarii/app/pt/{ptId}` — outages for one heating point
Same as sector. `ptId` is the heating-point UUID.
`tip` values: `Deficienta INC`, `Deficienta ACC/INC`, `Oprire ACC/INC`
(`INC` = heating, `ACC` = hot water; `Oprire` = shut off, `Deficienta` = deficit).

## `GET strazi/nume/{name}` — street search
```json
[{ "id": 4327, "nume": "Unirii", "tip": "Spl", "numeCuStrada": "Spl Unirii" }]
```
The service matches the diacritics-free, lowercased name; the integration
normalizes the query automatically. Returns the street `id`.

## `GET punctetermice/strada/lite/{streetId}` — heating points on a street
```json
[{ "id": "uuid", "sector": 3, "denumire": "8 Doamna Ghica",
   "strazi": [ { "stradaId": 4327, "numeStrada": "Spl Unirii", "descriere": "313A" } ] }]
```
`id` is the heating-point UUID used by `avarii/app/pt/{id}`.

## `GET punctetermice/localizate` — all heating points for the map
```json
[{ "denumire": "ALMO", "latitudine": 44.449, "longitudine": 26.125,
   "sector": 2, "status": "…", "tipAvarie": "Deficienta INC",
   "remediere": "09.12.2026 12:00", "avarieId": "uuid" }]
```
Points with no outage have null `status`/`avarieId`.
