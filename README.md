# 📈 Swingtrader Co-Pilot (Global & BÉT)

Személyre szabott, zajmentes **swingtrade döntéstámogató és kockázatkezelő alkalmazás** Streamlit alapokon. Több tőzsdei régiót (**USA, Európa, Magyarország/BÉT, Ázsia**) kezel valós idejű devizaváltással (**HUF** elszámolással), Long és Short irányú technikai szűréssel, valamint automatikus kockázat- és hibafigyelő radarral.

> **⚠️ Jogi nyilatkozat:** Az alkalmazás kizárólag oktatási és döntéselőkészítő célokat szolgál, nem minősül befektetési tanácsadásnak. A piaci adatok az ingyenes Yahoo Finance (`yfinance`) felületről érkeznek, ezért megbízás leadása előtt mindig ellenőrizd az élő árakat és feltételeket a brókerednél (pl. IBKR).

---

## 🚀 Hogyan használd az alkalmazást? (Napi rutin)

### 0. Beállítások a bal oldali sávon (Sidebar)
1. **Piac / Régió kiválasztása:** Válaszd ki, hol szeretnél kereskedni (`🇺🇸 USA`, `🇪🇺 Európa`, `🇭🇺 Magyarország (BÉT)`, `🌏 Ázsia`). Az app automatikusan betölti a helyi benchmark indexeket, figyelőlistát és élő devizaárfolyamot (`USD/HUF`, `EUR/HUF`, `JPY/HUF`, `HKD/HUF`).
2. **Aktív tőke & Kockázat:** Add meg a kereskedésre szánt tőkédet **forintban (HUF)** és a kötésenkénti maximális kockázatot (ajánlott: `1.0% – 1.5%`). A rendszer kiszámolja a forintban és helyi devizában megengedett maximum veszteséget.

---

### 1. fül: 🎯 Napi Long Co-Pilot (Vételi ügyletekhez)
1. **Piaci Rezsim ellenőrzése:**
   * 🟢 **Zöld:** Trendelő piac – teljes tőkével kereshetsz Long belépőket.
   * 🟡 **Sárga:** Óvatos / vegyes piac – csak a legerősebb jelölteket válaszd, csökkentett mérettel.
   * 🔴 **Piros:** Eső vagy oldalazó piac – **ne erőltesd a Long vételeket**, válts át a 3. (Short) fülre!
2. **Napi Long Jelöltek:** A szkenner automatikusan besorolja a figyelőlistád részvényeit (`🔥 Forgalom-robbanás`, `🎯 Visszahúzás SMA20-hoz`, `🚀 Lendület`).
3. **Pozícióméretező & Grafikon:** Írd be a kiszemelt részvény tickerét. Az app betölti az utolsó záróárat és egy `-5%`-os javasolt Stop-Loss szintet, majd kiszámolja a **pontosan megvásárolható darabszámot** a forintkockázatod alapján.
4. **Aktív Pozíciók & Pajzs:** Írd be a meglévő kötéseid belépőárát és dátumát. A rendszer figyelmeztet, ha lejárt a **10 napos Time-Stop** (`< +3%` profitnál), ha **5 napon belül gyorsjelentés** jön, vagy ha **piros zászlós hír** (`CEO resign`, `guidance cut`, `SEC` stb.) jelent meg.
5. **🚨 Élő Top 10 Hiba-Radar (a lap alján):** Kötés előtt mindig nézd meg! Valós időben jelzi, ha rossz piaci környezetben, túl szűk/tág stoppal, túlméretezve, SMA20 alatt vagy gyorsjelentés előtt lépnél be.

---

### 2. fül: 🕰️ Időszakos Múlt, Devizahatás & Sokkok
* **Dátumcsúszka:** Állíts be tetszőleges kezdő- és végdátumot az elmúlt 1 évből.
* **Devizahatás bontása:** Megmutatja, mennyit hoztak a vezető részvények saját devizában (`USD`, `EUR` stb.), mennyit forintban (`HUF`), és **pontosan hány forintot tett hozzá vagy vett el a devizaárfolyam változása**.
* **Váratlan Esések & Kiugrások (Sokk-kereső):** Kiszűri a kiválasztott időszak nagy egynapos kilengéseit (pl. `±7%` felett), és megmutatja, hogyan reagált az árfolyam az eseményt követő **5 kereskedési napon**.

---

### 3. fül: 📉 Short Jelöltek & Méretező (Esésre játszó ügyletekhez)
* Akkor használd, ha a Piaci Rezsim pirosat (`🔴`) mutat.
* **Short Szkenner:** Keresi a nagy forgalmú letöréseket (`💥`) és az SMA20 ellenálláshoz történő visszapattanásokat (`🎯`).
* **Fordított Pozícióméretező:** A Stop-Loss szintet a belépő ár **felett** kezeli (`Stop > Belépő`), és kiszámolja a shortolható darabszámot. *(Belépés előtt az IBKR-ben mindig ellenőrizd a részvény kölcsönözhetőségét és a Borrow Fee díját!)*

---

## 🛠️ Fájlstruktúra
* `app.py` – A fő Streamlit felhasználói felület, számítások és az Élő Top 10 Hiba-Radar.
* `markets.py` – Régiók (USA, Európa, BÉT, Ázsia), figyelőlisták, benchmarkok és devizapárok leképezése.
* `config.py` – Személyes tőke-, kockázati- és Time-Stop szabályok.
* `requirements.txt` – Szükséges Python csomagok.
