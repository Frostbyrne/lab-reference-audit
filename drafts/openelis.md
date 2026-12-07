TITLE: Seed data: wrong male MCH (TCMH) normal range (0.05-0.2 pg) and female RBC range in dbInit; wrong LOINC on Dissolved Oxygen example test

### Affected area
Database seed (`db/dbInit/OpenELIS-Global.sql`, loaded into every fresh database container by `db/Dockerfile` through `/docker-entrypoint-initdb.d`, and by the Linux installer's `setup_OpenELIS.py`), plus the example test catalog under `volume/configuration`.

All links point to `075c003f`, which is the current `develop` HEAD.

### 1. TCMH (MCH), male normal range is 0.05-0.2 pg

https://github.com/DIGI-UW/OpenELIS-Global-2/blob/075c003f1ba83011f729802205cc86e789162c06/db/dbInit/OpenELIS-Global.sql#L15483

```
85	189	4	0	Infinity	M	0.0500000000000000028	0.200000000000000011	0	100	...
```

Test 189 is `TCMH` (unit 16 = `pg`, Hematology, numeric). The female row for the same test (L15492) is `25.6 - 32.2` pg. Adult MCH is about 27-33 pg, so the male range is about 150x too low, and every male MCH result is flagged high.

The values match `result_limits` row 10 exactly (test 10, 24h urine beta-HCG: `0.0500000000000000028 / 0.200000000000000011`), so this looks like a copy-paste.

**Expected:** a male range on the pg scale. For example, reuse the female values (25.6-32.2) or a local adult MCH reference of about 27-33 pg.

### 2. RBC count (test 14), adult female lower limit is above the male one

https://github.com/DIGI-UW/OpenELIS-Global-2/blob/075c003f1ba83011f729802205cc86e789162c06/db/dbInit/OpenELIS-Global.sql#L15416-L15417

```
17	14	4	12	Infinity	M	4.5	6	0	10
18	14	4	12	Infinity	F	4.79999999999999982	5.5	0	10
```

Test 14 is "Numération des globules rouges / Red Blood Cells Count (RBC)" in million/mm3. The female range (4.8-5.5) has a higher lower limit than the male range (4.5-6.0). Usual adult female references are about 3.8-5.2 x10^6/µL; for example, Dacie & Lewis gives F 3.8-4.8 and M 4.5-5.5. With 4.8 as the lower limit, many healthy women are flagged low.

The same file's newer RBC test 186 (`GR`, L15484-15485) already uses F 3.93-5.22 and M 4.63-6.08.

**Expected:** a female range in line with test 186 or a standard reference, for example about 3.9-5.2.

### 3. Example test catalog: "Dissolved Oxygen" (water) mapped to a blood-gas LOINC

https://github.com/DIGI-UW/OpenELIS-Global-2/blob/075c003f1ba83011f729802205cc86e789162c06/volume/configuration/backend/tests/example-tests.csv#L116

```
Dissolved Oxygen,Water Quality,Surface Water|Groundwater,19224-5,Y,Y,203,mg/L,...
```

LOINC 19224-5 is "Oxygen saturation in Mixed venous blood" (property MFr, a fraction). It does not describe dissolved oxygen in water measured in mg/L. This file is a template and is not loaded by default. Sites that copy it would export these water results with a blood oxygen-saturation code. Either remove the LOINC code or replace it with one for dissolved oxygen in water, if one exists.

### Checks done
- No Liquibase changeset that corrects rows 85, 17 or 18 was found. `2.3.x.x/minor_fixes.xml` only converts `min_age`/`max_age`.
- Existing installs seeded from dbInit would keep these values after the seed file is fixed. A Liquibase changeset that updates `result_limits` rows 85 and 18 (if still unchanged) may be needed as well as editing the seed.

Found by an independent audit (https://github.com/Frostbyrne/lab-reference-audit); prepared by an AI system (Claude, Anthropic) and hand-verified.