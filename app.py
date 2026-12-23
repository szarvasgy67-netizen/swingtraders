import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import requests
from io import StringIO
from datetime import datetime, date
import config

st.set_page_config(page_title="Swingtrader Co-Pilot", page_icon="📈", layout="wide")

st.info(
    "ℹ️ **Jogi és befektetési tájékoztató:** Ez az alkalmazás mesterséges intelligencia (AI) közreműködésével készült. "
    "A megjelenő piaci adatok, technikai elemzések és kereskedési jelzések kizárólag tájékoztató és oktatási célokat szolgálnak – "
    "nem minősülnek befektetési tanácsadásnak, pénzügyi ajánlásnak vagy értékpapír vételére/eladására vonatkozó felhívásnak. "
    "A tőzsdei kereskedés magas kockázattal jár!"
)

RED_FLAG_KEYWORDS = (
    "ceo", "resign", "step down", "steps down", "depart",
    "guidance", "cut", "lower", "miss", "misses", "sec",
    "investigation", "lawsuit", "downgrade", "halt"
)

TOP_IT_TICKERS = (
    "NVDA", "MSFT", "AAPL", "GOOGL", "AMZN", "META",
    "AVGO", "ORCL", "CRM", "AMD", "ADBE", "PLTR", "MU", "QCOM"
)

@st.cache_data(ttl=3600)
def get_usdhuf():
    try:
        df = yf.download("HUF=X", period="5d", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        if not df.empty:
            return float(df["Close"].iloc[-1])
    except Exception:
        pass
    return 385.0

@st.cache_data(ttl=1800)
def analyze_market_regime():
    results = {}
    for ticker in config.BENCHMARK_TICKERS:
        try:
            df = yf.download(ticker, period="6mo", progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            if df.empty or len(df) < 50:
                continue
            df["SMA20"] = df["Close"].rolling(20).mean()
            df["SMA50"] = df["Close"].rolling(50).mean()
            last_close = float(df["Close"].iloc[-1])
            sma20 = float(df["SMA20"].iloc[-1])
            sma50 = float(df["SMA50"].iloc[-1])
            sma20_prev = float(df["SMA20"].iloc[-5])
            sma20_slope = ((sma20 - sma20_prev) / sma20_prev) * 100 if sma20_prev else 0.0

            if last_close > sma20 > sma50 and sma20_slope > 0.2:
                regime = "🟢 TRENDELŐ (Zöld lámpa - 100% tőke)"
            elif last_close > sma50:
                regime = "🟡 ÓVATOS / VEGYES (Sárga - 50% tőke)"
            else:
                regime = "🔴 OLDALAZÓ / ESŐ (Piros - Ne erőltesd!)"

            results[ticker] = {
                "price": last_close,
                "sma20": sma20,
                "sma50": sma50,
                "slope": sma20_slope,
                "regime": regime
            }
        except Exception:
            continue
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

            tr = pd.concat([
                df["High"] - df["Low"],
                np.abs(df["High"] - df["Close"].shift()),
                np.abs(df["Low"] - df["Close"].shift())
            ], axis=1).max(axis=1)
            df["ATR"] = tr.rolling(14).mean()

            close = float(df["Close"].iloc[-1])
            sma20 = float(df["SMA20"].iloc[-1])
            sma50 = float(df["SMA50"].iloc[-1])
            rsi = float(df["RSI"].iloc[-1])
            atr_pct = (float(df["ATR"].iloc[-1]) / close) * 100
            dist_sma20 = ((close - sma20) / sma20) * 100
            rvol = float(df["Volume"].iloc[-1]) / float(df["VOL20"].iloc[-1]) if float(df["VOL20"].iloc[-1]) > 0 else 1.0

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
    try:
        df_c = yf.download(ticker, period="4mo", progress=False)
        if isinstance(df_c.columns, pd.MultiIndex):
            df_c.columns = df_c.columns.get_level_values(0)
        if not df_c.empty:
            df_c["SMA20"] = df_c["Close"].rolling(20).mean()
            df_c["SMA50"] = df_c["Close"].rolling(50).mean()
        return df_c
    except Exception:
        return pd.DataFrame()
def check_position_status(ticker, entry_price, entry_date_val):
    """Ellenőrzi az aktuális árat, a hozamot, az eltelt napokat (Time-Stop) és a gyorsjelentést."""
    try:
        stock = yf.Ticker(ticker)
        hist = stock.history(period="5d")
        if hist.empty:
            return None
        current_price = float(hist["Close"].iloc[-1])
        pnl_pct = ((current_price - entry_price) / entry_price) * 100

        if isinstance(entry_date_val, date):
            entry_dt = entry_date_val
        else:
            entry_dt = datetime.strptime(str(entry_date_val).strip()[:10], "%Y-%m-%d").date()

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

        return {
            "Ticker": ticker,
            "Belépő ($)": round(entry_price, 2),
            "Aktuális ($)": round(current_price, 2),
            "Hozam (%)": round(pnl_pct, 2),
            "Eltelt nap": trading_days,
            "Állapot": status,
            "Gyorsjelentés": earnings_warning
        }
    except Exception:
        return None

def scan_breaking_news(ticker):
    """Lekéri a legfrissebb híreket és piros zászlót tesz a veszélyes kulcsszavakra."""
    alerts = []
    try:
        stock = yf.Ticker(ticker)
        news_list = stock.news or []
        for item in news_list[:5]:
            content = item.get("content", item)
            title = content.get("title", "")
            if not title:
                continue
            flagged = any(kw in title.lower() for kw in RED_FLAG_KEYWORDS)
            prefix = "🚨 [PIROS ZÁSZLÓ]" if flagged else "📰"
            alerts.append(f"{prefix} {title}")
    except Exception:
        pass
    return alerts

@st.cache_data(ttl=86400)
def get_sp500_tickers():
    try:
        url = "https://wikipedia.org"
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(url, headers=headers, timeout=10)
        tables = pd.read_html(StringIO(resp.text))
        tickers = tables[0]["Symbol"].str.replace(".", "-", regex=False).tolist()
        return tickers
    except Exception:
        return list(set(list(TOP_IT_TICKERS) + [
            "TSLA", "JPM", "V", "UNH", "XOM", "WMT", "LLY", "MA", "PG", "HD",
            "COST", "NFLX", "JNJ", "ABBV", "BAC", "KO", "PEP", "TMO", "DIS", "MCD"
        ]))

@st.cache_data(ttl=3600)
def analyze_period_it_and_fx(tickers, start_date, end_date, invest_huf=1_000_000):
    end_plus = pd.to_datetime(end_date) + pd.Timedelta(days=1)
    fx = yf.download("HUF=X", start=start_date, end=end_plus, progress=False)
    if isinstance(fx.columns, pd.MultiIndex):
        fx.columns = fx.columns.get_level_values(0)
    if fx.empty:
        return pd.DataFrame(), 0.0, 0.0, 0.0

    fx_start = float(fx["Close"].iloc[0])
    fx_end = float(fx["Close"].iloc[-1])
    fx_change_pct = ((fx_end - fx_start) / fx_start) * 100

    rows = []
    for t in tickers:
        try:
            df = yf.download(t, start=start_date, end=end_plus, progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            if len(df) < 2:
                continue

            p_start = float(df["Close"].iloc[0])
            p_end = float(df["Close"].iloc[-1])
            p_max = float(df["High"].max())
            p_min = float(df["Low"].min())

            ret_usd = ((p_end - p_start) / p_start) * 100
            max_gain_usd = ((p_max - p_start) / p_start) * 100
            max_dd_usd = ((p_min - p_start) / p_start) * 100

            val_start_huf = p_start * fx_start
            val_end_huf = p_end * fx_end
            ret_huf = ((val_end_huf - val_start_huf) / val_start_huf) * 100
            fx_impact = ret_huf - ret_usd

            profit_huf = invest_huf * (ret_huf / 100)
            fx_diff_huf = invest_huf * (fx_impact / 100)

            rows.append({
                "Ticker": t,
                "Kezdő ($)": round(p_start, 2),
                "Záró ($)": round(p_end, 2),
                "Hozam USD (%)": round(ret_usd, 2),
                "Devizahatás (%)": round(fx_impact, 2),
                "Valós Hozam HUF (%)": round(ret_huf, 2),
                "HUF Eredmény (Ft)": round(profit_huf),
                "Deviza hatás (Ft)": round(fx_diff_huf),
                "Max. Elérhető USD (%)": round(max_gain_usd, 2),
                "Max. Beesés USD (%)": round(max_dd_usd, 2),
            })
        except Exception:
            continue

    return pd.DataFrame(rows), fx_start, fx_end, fx_change_pct

@st.cache_data(ttl=3600)
def scan_sp500_shocks(start_date, end_date, min_daily_move_pct=8.0, limit_tickers=150):
    tickers = get_sp500_tickers()[:limit_tickers]
    end_plus = pd.to_datetime(end_date) + pd.Timedelta(days=1)
    data = yf.download(tickers, start=start_date, end=end_plus, group_by="ticker", progress=False, threads=True)
    shocks = []

    for t in tickers:
        try:
            if t not in data.columns.get_level_values(0):
                continue
            df = data[t].dropna()
            if len(df) < 5:
                continue
            df["Daily_Ret"] = df["Close"].pct_change() * 100
            df["Vol_Avg20"] = df["Volume"].rolling(20).mean()

            extreme_days = df[df["Daily_Ret"].abs() >= min_daily_move_pct]
            for dt, row in extreme_days.iterrows():
                rvol = row["Volume"] / row["Vol_Avg20"] if pd.notna(row["Vol_Avg20"]) and row["Vol_Avg20"] > 0 else 1.0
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
# ==========================================
# OLDALSÁV (SIDEBAR)
# ==========================================
st.sidebar.title("⚙️ Swingtrader Beállítások")
usdhuf = get_usdhuf()
st.sidebar.metric("Élő USD/HUF", f"{usdhuf:.2f} Ft")

capital_huf = st.sidebar.number_input(
    "Aktív tőke (HUF)",
    min_value=500_000,
    max_value=20_000_000,
    value=config.CURRENT_CAPITAL_HUF,
    step=150_000
)
capital_usd = capital_huf / usdhuf
risk_pct = st.sidebar.slider("Max. kockázat / trade (%)", 0.5, 2.5, config.RISK_PER_TRADE_PCT * 100, 0.25) / 100
max_risk_huf, max_risk_usd = capital_huf * risk_pct, capital_usd * risk_pct

st.sidebar.divider()
st.sidebar.write(f"**Tőke USD-ben:** `${capital_usd:,.0f}`")
st.sidebar.write(f"**Célkeret (Max):** `{config.MAX_CAPITAL_HUF:,.0f} Ft`")
st.sidebar.write(f"**Max. bukó / kötés:** `{max_risk_huf:,.0f} Ft` (`${max_risk_usd:.0f}`)")
st.sidebar.write(f"**Max. egyszerre futó pozíció:** `{config.MAX_POSITIONS} db`")
st.sidebar.write(f"**Time-Stop szabály:** `{config.TIME_STOP_DAYS} nap` (min. `+{config.TIME_STOP_MIN_PROFIT*100:.0f}%`)")

# ==========================================
# FŐ FELÜLET (FÜLEK)
# ==========================================
st.title("📈 Swingtrader Co-Pilot")
main_tab1, main_tab2 = st.tabs(("🎯 Napi Swing Co-Pilot", "🕰️ Időszakos Múlt, USD/HUF Hatás & S&P 500 Sokkok"))

# ------------------------------------------
# 1. FÜL: NAPI KERESKEDÉS & POZÍCIÓK
# ------------------------------------------
with main_tab1:
    st.subheader("1. Piaci Rezsim (Érdemes most kereskedni?)")
    regime_data = analyze_market_regime()
    if regime_data:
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
            scan_watchlist.clear()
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
        fig.add_trace(go.Candlestick(
            x=chart_df.index, open=chart_df["Open"], high=chart_df["High"],
            low=chart_df["Low"], close=chart_df["Close"], name=sel_ticker
        ))
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["SMA20"], line=dict(color="royalblue", width=1.5), name="SMA 20"))
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["SMA50"], line=dict(color="orange", width=1.5), name="SMA 50"))
        fig.add_hline(y=entry_price, line_dash="dash", line_color="green", annotation_text=f"Belépő: ${entry_price}")
        fig.add_hline(y=stop_price, line_dash="dash", line_color="red", annotation_text=f"Stop-Loss: ${stop_price}")
        fig.update_layout(height=450, xaxis_rangeslider_visible=False, margin=dict(l=10, r=10, t=30, b=10), template="plotly_dark")
        st.plotly_chart(fig, use_container_width=True)

    st.divider()
    st.subheader("4. Aktív Pozíciók & Pajzs (Time-Stop + Hírradar)")
    default_positions = pd.DataFrame([
        {"Ticker": "ADBE", "Belépő ($)": 235.0, "Belépés dátuma": "2026-11-10"},
        {"Ticker": "NVDA", "Belépő ($)": 142.0, "Belépés dátuma": "2026-11-20"}
    ])
    edited_df = st.data_editor(default_positions, num_rows="dynamic", use_container_width=True)

    active_count = len([r for _, r in edited_df.iterrows() if str(r.get("Ticker", "")).strip()])
    if active_count > config.MAX_POSITIONS:
        st.warning(f"⚠️ Figyelem: {active_count} aktív pozíciód van, ami meghaladja a szabályzatban rögzített maximumot ({config.MAX_POSITIONS} db)!")

    if st.button("🛡️ Pozíciók és Hírek ellenőrzése"):
        status_rows = [
            res for _, row in edited_df.iterrows()
            if str(row["Ticker"]).strip() and pd.notna(row["Belépő ($)"]) and pd.notna(row["Belépés dátuma"])
            and (res := check_position_status(str(row["Ticker"]).strip().upper(), float(row["Belépő ($)"]), row["Belépés dátuma"]))
        ]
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

# ------------------------------------------
# 2. FÜL: IDŐSZAKOS VISSZATEKINTŐ ELEMZŐ
# ------------------------------------------
with main_tab2:
    st.subheader("📅 Vizsgált Időszak Kiválasztása")
    today_dt = date.today()
    min_dt = today_dt - pd.Timedelta(days=365)
    default_start = today_dt - pd.Timedelta(days=90)

    start_dt, end_dt = st.slider(
        "Húzd a csúszkát a kezdő és végdátum beállításához:",
        min_value=min_dt,
        max_value=today_dt,
        value=(default_start, today_dt),
        format="YYYY-MM-DD"
    )
    days_selected = (end_dt - start_dt).days
    st.caption(f"Kiválasztott időszak: **{start_dt}** → **{end_dt}** ({days_selected} naptári nap)")

    st.divider()
    st.subheader("💻 Top IT Részvények Teljesítménye & USD/HUF Devizahatás")

    col_it1, col_it2 = st.columns((2, 1))
    selected_it = col_it1.multiselect("Vizsgált IT részvények", TOP_IT_TICKERS, default=TOP_IT_TICKERS[:8])
    sim_invest_huf = col_it2.number_input(
        "Szimulált befektetés részvényenként (Ft)",
        min_value=100_000,
        max_value=10_000_000,
        value=1_000_000,
        step=100_000
    )

    if selected_it and start_dt < end_dt:
        df_it, fx_s, fx_e, fx_chg = analyze_period_it_and_fx(selected_it, start_dt, end_dt, sim_invest_huf)

        if fx_s > 0:
            m1, m2, m3 = st.columns(3)
            m1.metric(f"USD/HUF ({start_dt})", f"{fx_s:.2f} Ft")
            m2.metric(f"USD/HUF ({end_dt})", f"{fx_e:.2f} Ft", f"{fx_chg:+.2f}%")
            m3.metric(
                "Forint–Dollár hatás iránya",
                "Gyengülő HUF (segített)" if fx_chg > 0 else "Erősödő HUF (csökkentett)",
                f"{fx_chg:+.2f}%"
            )

        if not df_it.empty:
            st.dataframe(df_it.sort_values(by="Valós Hozam HUF (%)", ascending=False), use_container_width=True, hide_index=True)

            fig_fx = go.Figure()
            fig_fx.add_trace(go.Bar(x=df_it["Ticker"], y=df_it["Hozam USD (%)"], name="Hozam USD-ben (%)", marker_color="#3b82f6"))
            fig_fx.add_trace(go.Bar(x=df_it["Ticker"], y=df_it["Valós Hozam HUF (%)"], name="Valós Hozam HUF-ban (%)", marker_color="#10b981"))
            fig_fx.update_layout(
                barmode="group",
                title=f"USD Hozam vs. Forintosított (HUF) Hozam ({start_dt} – {end_dt})",
                template="plotly_dark",
                height=400,
                margin=dict(l=10, r=10, t=40, b=10)
            )
            st.plotly_chart(fig_fx, use_container_width=True)

    st.divider()
    st.subheader("⚡ S&P 500 Váratlan Esések & Kiugrások a kiválasztott időszakban")

    col_s1, col_s2 = st.columns(2)
    shock_threshold = col_s1.slider("Minimális egynapos elmozdulás (%)", 5.0, 20.0, 8.0, 0.5)
    scan_limit = col_s2.selectbox("Vizsgált S&P 500 cégek száma", (100, 250, 503), index=0)

    if st.button("⚡ S&P 500 Kiugrások / Beszakadások keresése", type="primary"):
        with st.spinner("Történelmi adatok letöltése és elemzése..."):
            df_shocks = scan_sp500_shocks(start_dt, end_dt, min_daily_move_pct=shock_threshold, limit_tickers=scan_limit)
            if not df_shocks.empty:
                c_up = len(df_shocks[df_shocks["Napi változás (%)"] > 0])
                c_down = len(df_shocks[df_shocks["Napi változás (%)"] < 0])
                st.write(f"**Találatok:** `{len(df_shocks)}` extrém kereskedési nap (**{c_up}** kiugrás | **{c_down}** beszakadás)")
                st.dataframe(df_shocks, use_container_width=True, hide_index=True)
            else:
                st.info("Nem volt ekkora napi elmozdulás a kiválasztott időszakban.")
