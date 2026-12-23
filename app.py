import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, date
import config

st.set_page_config(page_title="Swingtrader Co-Pilot", page_icon="📈", layout="wide")
st.info(
    "ℹ️ **Jogi és befektetési tájékoztató:** Ez az alkalmazás mesterséges intelligencia (AI) közreműködésével készült. "
    "A megjelenő piaci adatok, technikai elemzések és kereskedési jelzések kizárólag tájékoztató és oktatási célokat szolgálnak – "
    "nem minősülnek befektetési tanácsadásnak, pénzügyi ajánlásnak vagy értékpapír vételére/eladására vonatkozó felhívásnak. "
    "A tőzsdei kereskedés magas kockázattal jár!"
)

RED_FLAG_KEYWORDS = [
    "ceo", "resign", "step down", "steps down", "depart", 
    "guidance", "cut", "lower", "miss", "misses", "sec", 
    "investigation", "lawsuit", "downgrade", "halt"
]

@st.cache_data(ttl=3600)
def get_usdhuf():
    try:
        df = yf.download("HUF=X", period="5d", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return float(df["Close"].iloc[-1])
    except Exception:
        return 385.0

@st.cache_data(ttl=1800)
def analyze_market_regime():
    results = {}
    for ticker in config.BENCHMARK_TICKERS:
        df = yf.download(ticker, period="6mo", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df["SMA20"] = df["Close"].rolling(20).mean()
        df["SMA50"] = df["Close"].rolling(50).mean()
        last_close = float(df["Close"].iloc[-1])
        sma20 = float(df["SMA20"].iloc[-1])
        sma50 = float(df["SMA50"].iloc[-1])
        sma20_slope = (sma20 - float(df["SMA20"].iloc[-5])) / float(df["SMA20"].iloc[-5]) * 100
        if last_close > sma20 > sma50 and sma20_slope > 0.2:
            regime = "🟢 TRENDELŐ (Zöld lámpa - 100% tőke)"
        elif last_close > sma50:
            regime = "🟡 ÓVATOS / VEGYES (Sárga - 50% tőke)"
        else:
            regime = "🔴 OLDALAZÓ / ESŐ (Piros - Ne erőltesd!)"
        results[ticker] = {"price": last_close, "sma20": sma20, "sma50": sma50, "slope": sma20_slope, "regime": regime}
    return results

@st.cache_data(ttl=1800)
def scan_watchlist(tickers):
    candidates = []
    for t in tickers:
        try:
            stock = yf.Ticker(t)
            df = stock.history(period="6mo")
            if len(df) < 60:
                continue
            df["SMA20"] = df["Close"].rolling(20).mean()
            df["SMA50"] = df["Close"].rolling(50).mean()
            df["VOL20"] = df["Volume"].rolling(20).mean()
            
            delta = df["Close"].diff()
            gain = (delta.where(delta > 0, 0)).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            df["RSI"] = 100 - (100 / (1 + (gain / loss)))
            
            tr = pd.concat([df["High"] - df["Low"], np.abs(df["High"] - df["Close"].shift()), np.abs(df["Low"] - df["Close"].shift())], axis=1).max(axis=1)
            df["ATR"] = tr.rolling(14).mean()
            
            close, sma20, sma50 = float(df["Close"].iloc[-1]), float(df["SMA20"].iloc[-1]), float(df["SMA50"].iloc[-1])
            rsi = float(df["RSI"].iloc[-1])
            atr_pct = (float(df["ATR"].iloc[-1]) / close) * 100
            dist_sma20 = ((close - sma20) / sma20) * 100
            rvol = float(df["Volume"].iloc[-1]) / float(df["VOL20"].iloc[-1]) if float(df["VOL20"].iloc[-1]) > 0 else 1.0
            
            # Fundamentális mutatók (P/E, Forward P/E, Bevételnövekedés)
            info = stock.info or {}
            pe = info.get("trailingPE")
            f_pe = info.get("forwardPE")
            rev_g = info.get("revenueGrowth")
            
            if rvol >= 1.5 and close > sma20 > sma50:
                setup = "🔥 Forgalom-robbanás!"
            elif close > sma50 and abs(dist_sma20) <= 3.5 and atr_pct >= 1.8:
                setup = "🎯 Visszahúzás SMA20-hoz"
            elif close > sma20 > sma50 and 50 <= rsi <= 68:
                setup = "🚀 Lendület (Momentum)"
            else:
                setup = "⚪ Várakozás"
                
            candidates.append({
                "Ticker": t,
                "Ár ($)": round(close, 2),
                "Setup": setup,
                "RVOL (x)": round(rvol, 2),
                "P/E": round(pe, 1) if pe else None,
                "Fwd P/E": round(f_pe, 1) if f_pe else None,
                "Bev. nő (%)": round(rev_g * 100, 1) if rev_g else None,
                "RSI (14)": round(rsi, 1),
                "ATR (%)": round(atr_pct, 2)
            })
        except Exception:
            continue
    return pd.DataFrame(candidates)

@st.cache_data(ttl=900)
def get_chart_data(ticker):
    df_c = yf.download(ticker, period="4mo", progress=False)
    if isinstance(df_c.columns, pd.MultiIndex):
        df_c.columns = df_c.columns.get_level_values(0)
    df_c["SMA20"] = df_c["Close"].rolling(20).mean()
    df_c["SMA50"] = df_c["Close"].rolling(50).mean()
    return df_c

def check_position_status(ticker, entry_price, entry_date_str):
    try:
        stock = yf.Ticker(ticker)
        hist = stock.history(period="5d")
        if hist.empty:
            return None
        current_price = float(hist["Close"].iloc[-1])
        pnl_pct = ((current_price - entry_price) / entry_price) * 100
        entry_dt = datetime.strptime(entry_date_str, "%Y-%m-%d").date()
        trading_days = max(0, len(pd.bdate_range(start=entry_dt, end=date.today())) - 1)
        if trading_days >= config.TIME_STOP_DAYS and pnl_pct < (config.TIME_STOP_MIN_PROFIT * 100):
            status = f"🚨 TIME-STOP! ({trading_days} napja áll, zárás javasolt)"
        elif pnl_pct >= (config.TIME_STOP_MIN_PROFIT * 100):
            status = f"🟢 CÉLBAN (+{pnl_pct:.1f}%, húzd fel a stopot!)"
        else:
            status = f"⏳ FUT ({trading_days}/{config.TIME_STOP_DAYS} nap)"
        earnings_warning = "Nincs közeli adat"
        try:
            cal = stock.calendar
            if isinstance(cal, dict) and "Earnings Date" in cal and len(cal["Earnings Date"]) > 0:
                next_earn = cal["Earnings Date"][0]
                if hasattr(next_earn, "date"):
                    next_earn = next_earn.date()
                if isinstance(next_earn, date):
                    days_to_earn = (next_earn - date.today()).days
                    if 0 <= days_to_earn <= 5:
                        earnings_warning = f"⚠️ VIGYÁZAT: {days_to_earn} nap múlva jelentés ({next_earn})!"
                    elif days_to_earn > 5:
                        earnings_warning = f"✅ {next_earn} ({days_to_earn} nap múlva)"
        except Exception:
            pass
        return {"Ticker": ticker, "Belépő ($)": round(entry_price, 2), "Aktuális ($)": round(current_price, 2), "Hozam (%)": round(pnl_pct, 2), "Eltelt nap": trading_days, "Állapot": status, "Gyorsjelentés": earnings_warning}
    except Exception:
        return None

def scan_breaking_news(ticker):
    alerts = []
    try:
        stock = yf.Ticker(ticker)
        for item in (stock.news or [])[:5]:
            content = item.get("content", item)
            title = content.get("title", "")
            if title:
                flagged = any(kw in title.lower() for kw in RED_FLAG_KEYWORDS)
                alerts.append(f"{'🚨 [PIROS ZÁSZLÓ]' if flagged else '📰'} {title}")
    except Exception:
        pass
    return alerts
st.sidebar.title("⚙️ Swingtrader Beállítások")
usdhuf = get_usdhuf()
st.sidebar.metric("Élő USD/HUF", f"{usdhuf:.2f} Ft")
capital_huf = st.sidebar.number_input("Aktív tőke (HUF)", 500_000, 20_000_000, config.CURRENT_CAPITAL_HUF, 150_000)
capital_usd = capital_huf / usdhuf
risk_pct = st.sidebar.slider("Max. kockázat / trade (%)", 0.5, 2.5, config.RISK_PER_TRADE_PCT * 100, 0.25) / 100
max_risk_huf, max_risk_usd = capital_huf * risk_pct, capital_usd * risk_pct
st.sidebar.divider()
st.sidebar.write(f"**Tőke USD-ben:** `${capital_usd:,.0f}`")
st.sidebar.write(f"**Max. bukó / kötés:** `{max_risk_huf:,.0f} Ft` (`${max_risk_usd:.0f}`)")
st.sidebar.write(f"**Time-Stop szabály:** `{config.TIME_STOP_DAYS} nap` (min. `+{config.TIME_STOP_MIN_PROFIT*100:.0f}%`)")

st.title("📈 Swingtrader Co-Pilot")
st.subheader("1. Piaci Rezsim (Érdemes most kereskedni?)")
regime_data = analyze_market_regime()
cols = st.columns(len(regime_data))
for idx, (ticker, data) in enumerate(regime_data.items()):
    with cols[idx]:
        st.info(f"**{ticker}** (${data['price']:.2f})\n\n{data['regime']}\n\nSMA20 meredekség: `{data['slope']:.2f}%`")

st.divider()
col_left, col_right = st.columns(2)
with col_left:
    st.subheader("2. Napi Swing Jelöltek")
    custom_tickers = st.text_input("Figyelt részvények (vesszővel elválasztva)", ", ".join(config.DEFAULT_WATCHLIST))
    ticker_list = [x.strip().upper() for x in custom_tickers.split(",") if x.strip()]
    if st.button("🔍 Szkennelés futtatása", type="primary"):
        st.cache_data.clear()
    df_scan = scan_watchlist(ticker_list)
    if not df_scan.empty:
        st.dataframe(df_scan.sort_values(by="Setup"), use_container_width=True, hide_index=True)

with col_right:
    st.subheader("3. Pozícióméretező")
    sel_ticker = st.text_input("Kiválasztott Ticker", "NVDA").upper()
    entry_price = st.number_input("Tervezett belépő ($)", min_value=1.0, value=155.0, step=0.5)
    stop_price = st.number_input("Stop-Loss szint ($)", min_value=0.5, value=147.0, step=0.5)
    if entry_price > stop_price:
        risk_per_share = entry_price - stop_price
        shares = int(max_risk_usd // risk_per_share)
        pos_value_usd = shares * entry_price
        pos_value_huf = pos_value_usd * usdhuf
        st.success(f"**Vásárolható mennyiség: {shares} db**")
        st.write(f"• Pozíció értéke: **{pos_value_huf:,.0f} Ft** (`${pos_value_usd:,.0f}`)")
        st.write(f"• Tőke arányában: **{(pos_value_huf / capital_huf)*100:.1f}%**")
        st.write(f"• Kockáztatott összeg: **{shares * risk_per_share * usdhuf:,.0f} Ft**")
        if pos_value_huf > capital_huf * 0.45:
            st.warning("⚠️ Egy pozícióba a tőkéd több mint 45%-át tennéd!")
    else:
        st.error("A belépő árnak nagyobbnak kell lennie a Stop-Loss árnál!")

st.divider()
st.subheader(f"📊 {sel_ticker} Technikai Grafikon & Stop-Loss Szintek")
chart_df = get_chart_data(sel_ticker)
if not chart_df.empty:
    fig = go.Figure()
    fig.add_trace(go.Candlestick(x=chart_df.index, open=chart_df["Open"], high=chart_df["High"], low=chart_df["Low"], close=chart_df["Close"], name=sel_ticker))
    fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["SMA20"], line=dict(color="royalblue", width=1.5), name="SMA 20"))
    fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["SMA50"], line=dict(color="orange", width=1.5), name="SMA 50"))
    fig.add_hline(y=entry_price, line_dash="dash", line_color="green", annotation_text=f"Belépő: ${entry_price}")
    fig.add_hline(y=stop_price, line_dash="dash", line_color="red", annotation_text=f"Stop-Loss: ${stop_price}")
    fig.update_layout(height=450, xaxis_rangeslider_visible=False, margin=dict(l=10, r=10, t=30, b=10), template="plotly_dark")
    st.plotly_chart(fig, use_container_width=True)

st.divider()
st.subheader("4. Aktív Pozíciók & Pajzs (Time-Stop + Hírradar)")
default_positions = pd.DataFrame([{"Ticker": "ADBE", "Belépő ($)": 235.0, "Belépés dátuma": "2026-11-10"}, {"Ticker": "NVDA", "Belépő ($)": 142.0, "Belépés dátuma": "2026-11-20"}])
edited_df = st.data_editor(default_positions, num_rows="dynamic", use_container_width=True)
if st.button("🛡️ Pozíciók és Hírek ellenőrzése"):
    status_rows = [res for _, row in edited_df.iterrows() if str(row["Ticker"]).strip() and pd.notna(row["Belépő ($)"]) and pd.notna(row["Belépés dátuma"]) and (res := check_position_status(str(row["Ticker"]).strip().upper(), float(row["Belépő ($)"]), str(row["Belépés dátuma"])))]
    if status_rows:
        st.dataframe(pd.DataFrame(status_rows), use_container_width=True, hide_index=True)
        st.markdown("#### 📡 Friss Hírradar a tartott részvényekhez")
        for r in status_rows:
            with st.expander(f"{r['Ticker']} – Legfrissebb hírek"):
                news = scan_breaking_news(r["Ticker"])
                for n in news:
                    st.error(n) if "PIROS ZÁSZLÓ" in n else st.write(n)
                if not news:
                    st.write("Nincs friss hír.")
# --- ÚJ MODUL: 3 HÓNAPOS VISSZATEKINTŐ & DEVIZAHATÁS ELEMZŐ ---

TOP_IT_TICKERS = ["AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "AVGO", "ORCL", "CRM", "AMD", "ADBE", "PLTR"]

@st.cache_data(ttl=3600)
def get_sp500_tickers():
    try:
        url = "https://wikipedia.org"
        tables = pd.read_html(url)
        tickers = tables[0]["Symbol"].str.replace(".", "-", regex=False).tolist()
        return tickers
    except Exception:
        # Tartalék lista, ha a Wikipedia nem elérhető
        return TOP_IT_TICKERS + ["TSLA", "JPM", "V", "UNH", "XOM", "WMT", "LLY", "MA", "PG", "HD", "COST", "NFLX"]

@st.cache_data(ttl=3600)
def analyze_3m_it_and_fx(tickers):
    fx = yf.download("HUF=X", period="3mo", progress=False)
    if isinstance(fx.columns, pd.MultiIndex):
        fx.columns = fx.columns.get_level_values(0)
    fx_start = float(fx["Close"].iloc[0])
    fx_end = float(fx["Close"].iloc[-1])
    fx_change_pct = ((fx_end - fx_start) / fx_start) * 100

    rows = []
    for t in tickers:
        try:
            df = yf.download(t, period="3mo", progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            if len(df) < 10:
                continue
            p_start = float(df["Close"].iloc[0])
            p_end = float(df["Close"].iloc[-1])
            p_max = float(df["High"].max())
            p_min = float(df["Low"].min())

            ret_usd = ((p_end - p_start) / p_start) * 100
            max_gain_usd = ((p_max - p_start) / p_start) * 100
            max_dd_usd = ((p_min - p_start) / p_start) * 100

            # Forintban számolt hozam (belépéskori vs. mai USD/HUF árfolyammal)
            val_start_huf = p_start * fx_start
            val_end_huf = p_end * fx_end
            ret_huf = ((val_end_huf - val_start_huf) / val_start_huf) * 100
            fx_impact = ret_huf - ret_usd

            rows.append({
                "Ticker": t,
                "3H Kezdő ($)": round(p_start, 2),
                "Aktuális ($)": round(p_end, 2),
                "Hozam USD (%)": round(ret_usd, 2),
                "Devizahatás (%)": round(fx_impact, 2),
                "Valós Hozam HUF (%)": round(ret_huf, 2),
                "Max. Elérhető (%)": round(max_gain_usd, 2),
                "Max. Visszaesés (%)": round(max_dd_usd, 2),
            })
        except Exception:
            continue

    return pd.DataFrame(rows), fx_start, fx_end, fx_change_pct

@st.cache_data(ttl=3600)
def scan_sp500_shocks(min_daily_move_pct=7.0, limit_tickers=150):
    tickers = get_sp500_tickers()[:limit_tickers]
    data = yf.download(tickers, period="3mo", group_by="ticker", progress=False, threads=True)
    shocks = []

    for t in tickers:
        try:
            df = data[t].dropna()
            if len(df) < 5:
                continue
            df["Daily_Ret"] = df["Close"].pct_change() * 100
            df["Vol_Avg20"] = df["Volume"].rolling(20).mean()

            extreme_days = df[df["Daily_Ret"].abs() >= min_daily_move_pct]
            for dt, row in extreme_days.iterrows():
                rvol = row["Volume"] / row["Vol_Avg20"] if pd.notna(row["Vol_Avg20"]) and row["Vol_Avg20"] > 0 else 1.0
                # Következő 5 kereskedési nap alakulása a sokk után (pattanás vagy továbbesés?)
                idx_loc = df.index.get_loc(dt)
                after_5d = None
                if idx_loc + 5 < len(df):
                    after_5d = ((df["Close"].iloc[idx_loc + 5] - row["Close"]) / row["Close"]) * 100

                shocks.append({
                    "Dátum": dt.strftime("%Y-%m-%d"),
                    "Ticker": t,
                    "Típus": "🚀 Kiugrott" if row["Daily_Ret"] > 0 else "💥 Beszakadt",
                    "Napi változás (%)": round(float(row["Daily_Ret"]), 2),
                    "Záróár ($)": round(float(row["Close"]), 2),
                    "Forgalom (RVOL)": round(float(rvol), 1),
                    "5 napos utóhatás (%)": round(float(after_5d), 2) if after_5d is not None else None
                })
        except Exception:
            continue

    res_df = pd.DataFrame(shocks)
    if not res_df.empty:
        res_df = res_df.sort_values(by="Dátum", ascending=False)
    return res_df

# --- FELÜLET (UI) MEGJELENÍTÉS ---
st.divider()
st.header("🕰️ 5. Múltbeli Teljesítmény & S&P 500 Sokk-Elemző (Elmúlt 3 Hónap)")

tab_it, tab_sp500 = st.tabs(["💻 Top IT Részvények & USD/HUF Hatás", "⚡ S&P 500 Váratlan Esések & Ugrások"])

with tab_it:
    st.markdown("Mennyit hoztak vagy buktak a vezető IT részvények az elmúlt 3 hónapban, és **mennyit torzított ezen a forint árfolyama**?")
    selected_it = st.multiselect("Vizsgált IT részvények", TOP_IT_TICKERS, default=TOP_IT_TICKERS[:8])
    
    if selected_it:
        df_it, fx_s, fx_e, fx_chg = analyze_3m_it_and_fx(selected_it)
        
        c1, c2, c3 = st.columns(3)
        c1.metric("USD/HUF 3 hónapja", f"{fx_s:.2f} Ft")
        c2.metric("USD/HUF most", f"{fx_e:.2f} Ft", f"{fx_chg:+.2f}%")
        c3.metric("Deviza hatása a HUF hozamra", f"{fx_chg:+.2f}%", help="Pozitív: a gyengülő forint növelte a forintban mért hozamodat. Negatív: az erősödő forint elvitt a hozamból.")

        if not df_it.empty:
            st.dataframe(df_it.sort_values(by="Valós Hozam HUF (%)", ascending=False), use_container_width=True, hide_index=True)

            # Összehasonlító oszlopdiagram: USD hozam vs. HUF hozam
            fig_fx = go.Figure()
            fig_fx.add_trace(go.Bar(x=df_it["Ticker"], y=df_it["Hozam USD (%)"], name="Hozam USD-ben (%)", marker_color="#3b82f6"))
            fig_fx.add_trace(go.Bar(x=df_it["Ticker"], y=df_it["Valós Hozam HUF (%)"], name="Valós Hozam HUF-ban (%)", marker_color="#10b981"))
            fig_fx.update_layout(
                barmode="group",
                title="USD Hozam vs. Forintosított (HUF) Hozam az elmúlt 3 hónapban",
                template="plotly_dark",
                height=400,
                margin=dict(l=10, r=10, t=40, b=10)
            )
            st.plotly_chart(fig_fx, use_container_width=True)

with tab_sp500:
    st.markdown("Váratlan egynapos kilengések az S&P 500 részvényeinél az elmúlt 3 hónapban (pl. gyorsjelentés, hír, szektor-sokk).")
    col_s1, col_s2 = st.columns(2)
    shock_threshold = col_s1.slider("Minimális napi elmozdulás (%)", 5.0, 20.0, 8.0, 0.5)
    scan_limit = col_s2.selectbox("Vizsgált S&P 500 cégek száma (gyorsaság miatt)", [100, 250, 503], index=0)

    if st.button("⚡ S&P 500 Kiugrások / Beszakadások keresése"):
        with st.spinner("Történelmi adatok letöltése és elemzése..."):
            df_shocks = scan_sp500_shocks(min_daily_move_pct=shock_threshold, limit_tickers=scan_limit)
            if not df_shocks.empty:
                st.write(f"**Találatok száma:** {len(df_shocks)} extrém kereskedési nap")
                st.dataframe(df_shocks, use_container_width=True, hide_index=True)
            else:
                st.info("Nem volt ekkora napi elmozdulás a kiválasztott körben.")
