# Vízállás – Home Assistant integráció

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz)
[![Validate](https://github.com/christophv32/ha-vizallas/actions/workflows/validate.yml/badge.svg)](https://github.com/christophv32/ha-vizallas/actions/workflows/validate.yml)

A **Duna, a Tisza, a Balaton** és a többi magyar folyó, patak és tó vízállása a Home Assistantben, **árvízi értesítéssel**. Az adatok a [www.vizugy.hu](https://www.vizugy.hu) hivatalos vízállás RSS-csatornájából jönnek, regisztráció nélkül. A kártya vele együtt települ.

<p>
  <img src="images/kartya.png" alt="A Duna vízállása Budapestnél, alatta a többi mérce" width="44%">
  <img src="images/arviz.png" alt="Ugyanez I. fokú készültségi szint felett" width="44%">
</p>

*(Balra valódi mérések. Jobbra szemléltetés: így néz ki, ha a víz eléri az I. fokú szintet.)*

> ⚠️ **Nem hivatalos integráció, és nem riasztórendszer.** Az adatok élő, ellenőrizetlen mérések, tájékoztató jellegűek, és késhetnek is. Árvíz idején a vízügyi igazgatóság, a katasztrófavédelem és az önkormányzat közléseit kövesd.

## Mit mutat?

- Az **aktuális vízállást**, a napi változást, és hogy a víz árad vagy apad.
- Az **elmúlt 7 napot**: a kártyán maga a víz a grafikon (a telepítéstől kezdve gyűlik).
- Mennyi van még az **I. fokú árvízvédelmi készültségi szintig**, és ha elérte, melyik foknál jár.
- Hogy a vízállás az évnek ebben a szakában **alacsony, átlagos vagy magas**.
- A **Balaton vízhőfokát**, ugyanilyen értékeléssel.
- A mérce teljes tartományát a valaha mért legkisebb és legnagyobb vízállás között.

## Telepítés

1. HACS → jobb felső ⋮ → **Egyéni tárolók** (Custom repositories) → `https://github.com/christophv32/ha-vizallas`, típus: **Integration**.
2. Keresd meg a **Vízállás**-t, telepítsd, és indítsd újra a Home Assistantet.
3. **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → Vízállás**

HACS nélkül: másold a `custom_components/vizallas` mappát a `config/custom_components/` mappába, majd indítsd újra.

## Beállítás

Kezdd el beírni a folyó, a tó vagy a település nevét, és válaszd ki a mércéket. Többet is választhatsz, később a **Konfigurálás** gombbal bővítheted vagy szűkítheted a listát.

<img src="images/beallitas.png" alt="A vízmércék kiválasztása" width="480">

| Hol? | Ezeket érdemes |
| --- | --- |
| Duna | Komárom, Esztergom, Nagymaros, Vác, Budapest, Paks, Baja, Duna Mohács |
| Tisza | Záhony, Tokaj, Szolnok, Csongrád, Szeged |
| Balaton | **Balaton átlag** (naponta egyszer), Siófok (negyedóránként, a szél miatt ingadozik) |
| Máshol | Rába, Körösök, Zala, Ipoly, Sajó, Zagyva és még sok kisebb víz |

Nagyjából ezer mérce közül választhatsz. A fontosabbaknál (kb. 130) a készültségi szintek és a rekordok is benne vannak, a többinél a vízállás, a változás és a legmagasabb mért érték látszik. Ha egy mérce több mint egy napja nem küldött adatot, a szenzora „Nem elérhető” lesz.

## Kártya

Irányítópult → szerkesztés → **Kártya hozzáadása → Vízállás**. Magától megtalálja a mércéidet. A lista egyik sorára koppintva az a mérce kerül a nagy képre. Amelyik készültségi szint felett jár, magától előre kerül.

> **Nem látod a kártyát?** Előbb az integrációt kell hozzáadni a **Beállítások → Eszközök és szolgáltatások** alatt, a HACS csak letölti. Utána frissítsd az oldalt, telefonon zárd be és nyisd meg az alkalmazást. A kártya magától bekerül a **Beállítások → Irányítópultok → ⋮ → Erőforrások** közé. Ha az erőforrásaidat YAML-ban vezeted, neked kell felvenned: `/vizallas/vizallas-card.js`, típusa `module`.

<img src="images/balaton.png" alt="A Balaton vízállása a kártyán" width="420">

```yaml
type: custom:vizallas-card
title: Duna              # nem kötelező, a víz neve helyett
entities:                # nem kötelező, alapból mind
  - sensor.duna_budapest_vizallas
staff: true              # vízmérce a kép szélén
list: true               # lista a mércékről
animate: true            # mozgó hullámok
rating: true             # alacsony, átlagos vagy magas-e a víz
temperature: true        # vízhőfok (Balaton)
```

## Árvízi értesítés

Ha egy mérce átlép egy készültségi szintet felfelé vagy lefelé, `vizallas_keszultseg` esemény jön:

```yaml
alias: Árvízi értesítés
triggers:
  - trigger: event
    event_type: vizallas_keszultseg
actions:
  - action: notify.mobile_app_telefonod
    data:
      title: >-
        {% set v = trigger.event.data %}
        {{ '🌊 Árvízi szint: ' if v.emelkedett else '✅ Csökkent: ' }}{{ v.nev }}
      message: >-
        {% set v = trigger.event.data %}
        {{ v.szint | round }} cm, készültségi szint: {{ v.uj_szoveg }}
mode: queued
```

Az eseményben: `nev`, `allomas`, `viz`, `szint`, `valtozas_24h`, `irany` (`arad`, `apad`, `stagnal`), `regi`, `uj` (0–3), `uj_szoveg`, `emelkedett`.

**Saját szint** (például a stég, a pince vagy a horgászhely miatt):

```yaml
alias: Magas a Duna
triggers:
  - trigger: numeric_state
    entity_id: sensor.duna_budapest_vizallas
    above: 450
actions:
  - action: notify.mobile_app_telefonod
    data:
      message: "A Duna {{ states('sensor.duna_budapest_vizallas') | round }} cm Budapestnél."
```

## Entitások

Mércénként egy eszköz jön létre:

| Entitás | Tartalom |
| --- | --- |
| Vízállás | cm, attribútumban: napi változás, irány, fokozat, a következő fok, rekordok, 7 napos előzmény |
| Vízhőfok | °C, csak a balatoni mércéknél. Attribútumban: értékelés, a szokásos tartomány, eltérés, napi változás |
| Árvízi készültség | be, ha a víz az I. fokú szinten vagy felette van (csak ahol van megállapított szint) |

## Alacsony, átlagos vagy magas?

A vízállást és a vízhőfokot is a **2002–2025 közötti** mérésekhez viszonyítja, mindig az adott naptári nap körüli hetekhez:

| Értékelés | Jelentése |
| --- | --- |
| Nagyon alacsony / Nagyon magas | tíz évből legfeljebb egyszer ilyen |
| Alacsony / Magas | a szokásos sáv alatt, illetve felett |
| Átlagos | a szokásos sávban (az évek középső fele) |

- **Vízállás:** a Balatonnál, a Velencei-tónál, a Fertő tónál, valamint a Duna és a Tisza fontosabb mércéinél (Nagybajcs, Győr, Komárom, Esztergom, Nagymaros, Vác, Budapest, Dunaújváros, Paks, Baja, Mohács, Vásárosnamény, Záhony, Tokaj, Tiszafüred, Szolnok, Csongrád, Szeged). A Balaton többi mércéjét a tó átlagához hasonlítja. Ez nem árvízi jelzés: a „Nagyon magas” is lehet jóval az I. fok alatt.
- **Vízhőfok:** a Balaton vizét a HungaroMet **Siófoknál** méri, ezért minden balatoni mércénél ez az érték látszik. A tó más részén a víz ettől eltérhet, főleg a sekély déli parton és nagy szélben.
- A Balatonnál az elmúlt 24 óra átlaga számít, ha már összegyűlt, hogy a szél vagy egy meleg délután ne tévesszen meg.

## Tudnivalók

- A vízállás a **mérce nullpontjától** mért érték, nem a meder mélysége. Ezért lehet negatív is, és ezért nem hasonlítható össze két település száma.
- A fokozatot az integráció a **mért szintből számolja**. A készültséget ténylegesen a vízügyi igazgatóság rendeli el, és ez eltérhet ettől.
- Hogy egy szint körül ingadozó víz ne küldjön óránként üzenetet, a fokozat csak akkor csökken, ha a víz legalább 5 cm-rel a szint alá ment.
- A Balatonnál és a tavaknál nincs ilyen árvízi szint, ott csak a vízállás és a változás látszik.
- Félóránként frissül. A folyók többségén óránként van új mérés.
- A csatorna mindig csak a legutolsó mérést tartalmazza, ezért az **előzményt az integráció maga gyűjti**: a napi változás egy nap, a teljes heti grafikon egy hét után áll össze.
- A készültségi szintek és a rekordok 2026 decemberi állapotot mutatnak.

## Adatforrás

- **Vízállások:** Országos Vízügyi Főigazgatóság, [www.vizugy.hu](https://www.vizugy.hu), a „Fontosabb vízmércék vízállásai” [RSS-csatorna](https://www.vizugy.hu/rss/?type=1). A csatorna a forrás feltüntetésével és linkelésével használható, ezért a kártya alján ott a hivatkozás, kérlek hagyd is ott.
- **Készültségi szintek, rekordok, folyamkilométerek, sokéves vízállások:** OVF, [data.vizugy.hu](https://data.vizugy.hu), a forrás feltüntetésével szabadon felhasználható.
- **Vízhőfok:** Adatbázis: Meteorológiai Adattár, HungaroMet Nonprofit Zrt., [odp.met.hu](https://odp.met.hu). A mért érték változtatás nélkül jelenik meg. A napi átlag, a napi változás és a szokásos tartomány ezekből a mérésekből **számított, feldolgozott adat**, nem a HungaroMet közlése.

Az integráció semmit nem küld ki rólad: a teljes csatornát tölti le, és a választott mércéket a saját Home Assistantedben keresi ki belőle.

## Licenc

A kód [MIT](LICENSE) licencű.
