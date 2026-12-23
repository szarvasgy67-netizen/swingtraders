import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, date
import config
from markets import MARKETS, get_ticker_fx_pair, fetch_sp500_all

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

@st.cache_data(ttl=3600)
def get_fx_rate(fx_ticker, fallback=1.0):
    if not fx_ticker:
        return 1.0
    try:
        df = yf.download(fx_ticker, period="5d", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        if not df.empty:
            return float(df["Close"].iloc[-1])
    except Exception:
        pass
    return fallback

@st.cache_data(ttl=1800)
def analyze_market_regime(benchmarks):
    results = {}
    for ticker in benchmarks:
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
                regime = "🔴 OLDALAZÓ / ESŐ (Piros - Longot ne, nézd a Short fület!)"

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

            tr = pd.concat((
                df["High"] - df["Low"],
                np.abs(df["High"] - df["Close"].shift()),
                np.abs(df["Low"] - df["Close"].shift())
            ), axis=1).max(axis=1)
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
                "Záróár": round(close, 2),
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
@st.cache_data(ttl=1800)
def scan_short_watchlist(tickers):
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

            tr = pd.concat((
                df["High"] - df["Low"],
                np.abs(df["High"] - df["Close"].shift()),
                np.abs(df["Low"] - df["Close"].shift())
            ), axis=1).max(axis=1)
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

            if rvol >= 1.5 and close < sma20 < sma50:
                setup = "💥 Letörés nagy forgalommal!"
            elif close < sma50 and abs(dist_sma20) <= 3.5 and atr_pct >= 1.8:
                setup = "🎯 Visszapattanás SMA20 ellenálláshoz"
            elif close < sma20 < sma50 and 32 <= rsi <= 50:
                setup = "📉 Eső lendület (Bearish)"
            else:
                setup = "⚪ Várakozás"

            candidates.append({
                "Ticker": t,
                "Záróár": round(close, 2),
                "Short Setup": setup,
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
            "Belépő": round(entry_price, 2),
            "Aktuális": round(current_price, 2),
            "Hozam (%)": round(pnl_pct, 2),
            "Eltelt nap": trading_days,
            "Állapot": status,
            "Gyorsjelentés": earnings_warning
        }
    except Exception:
        return None

def scan_breaking_news(ticker):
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

@st.cache_data(ttl=3600)
def analyze_period_multicurrency(tickers, default_fx_ticker, start_date, end_date, invest_huf=1_000_000):
    end_plus = pd.to_datetime(end_date) + pd.Timedelta(days=1)
    fx_cache = {}
    rows = []

    for t in tickers:
        try:
            fx_pair, ccy = get_ticker_fx_pair(t, default_fx_ticker)
            if fx_pair is None:
                fx_s, fx_e = 1.0, 1.0
            else:
                if fx_pair not in fx_cache:
                    fx_df = yf.download(fx_pair, start=start_date, end=end_plus, progress=False)
                    if isinstance(fx_df.columns, pd.MultiIndex):
                        fx_df.columns = fx_df.columns.get_level_values(0)
                    if not fx_df.empty:
                        fx_cache[fx_pair] = (float(fx_df["Close"].iloc[0]), float(fx_df["Close"].iloc[-1]))
                    else:
                        fx_cache[fx_pair] = (1.0, 1.0)
                fx_s, fx_e = fx_cache[fx_pair]

            df = yf.download(t, start=start_date, end=end_plus, progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            if len(df) < 2:
                continue

            p_start = float(df["Close"].iloc[0])
            p_end = float(df["Close"].iloc[-1])
            p_max = float(df["High"].max())
            p_min = float(df["Low"].min())

            ret_local = ((p_end - p_start) / p_start) * 100
            max_gain_local = ((p_max - p_start) / p_start) * 100
            max_dd_local = ((p_min - p_start) / p_start) * 100

            val_start_huf = p_start * fx_s
            val_end_huf = p_end * fx_e
            ret_huf = ((val_end_huf - val_start_huf) / val_start_huf) * 100
            fx_impact = ret_huf - ret_local

            profit_huf = invest_huf * (ret_huf / 100)
            fx_diff_huf = invest_huf * (fx_impact / 100)

            rows.append({
                "Ticker": t,
                "Deviza": ccy,
                "Kezdő ár": round(p_start, 2),
                "Záró ár": round(p_end, 2),
                "Helyi Hozam (%)": round(ret_local, 2),
                "Devizahatás (%)": round(fx_impact, 2),
                "Valós Hozam HUF (%)": round(ret_huf, 2),
                "HUF Eredmény (Ft)": round(profit_huf),
                "Deviza hatás (Ft)": round(fx_diff_huf),
                "Max. Elérhető (%)": round(max_gain_local, 2),
                "Max. Beesés (%)": round(max_dd_local, 2),
            })
        except Exception:
            continue

    return pd.DataFrame(rows)

@st.cache_data(ttl=3600)
def scan_market_shocks(universe_tickers, start_date, end_date, min_daily_move_pct=7.0):
    end_plus = pd.to_datetime(end_date) + pd.Timedelta(days=1)
    tickers = list(universe_tickers)
    data = yf.download(tickers, start=start_date, end=end_plus, group_by="ticker", progress=False, threads=True)
    shocks = []

    for t in tickers:
        try:
            if len(tickers) == 1:
                df = data.dropna()
            else:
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
                    "Záróár": round(float(row["Close"]), 2),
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
st.sidebar.title("🌍 Piac & Beállítások")
selected_market_name = st.sidebar.selectbox("Válassz tőzsdét / régiót:", tuple(MARKETS.keys()), index=0)
mkt = MARKETS[selected_market_name]

fx_rate = get_fx_rate(mkt["fx_ticker"], mkt["fallback_fx"])
if mkt["fx_ticker"]:
    st.sidebar.metric(f"Élő {mkt['currency'].split()[0]}/HUF", f"{fx_rate:.2f} Ft")
else:
    st.sidebar.metric("Elszámolási pénznem", "HUF (BÉT)")

capital_huf = st.sidebar.number_input(
    "Aktív tőke (HUF)",
    min_value=500_000,
    max_value=20_000_000,
    value=config.CURRENT_CAPITAL_HUF,
    step=150_000
)
capital_local = capital_huf / fx_rate
risk_pct = st.sidebar.slider("Max. kockázat / trade (%)", 0.5, 2.5, config.RISK_PER_TRADE_PCT * 100, 0.25) / 100
max_risk_huf = capital_huf * risk_pct

st.sidebar.divider()
if mkt["fx_ticker"]:
    st.sidebar.write(f"**Tőke helyi devizában:** `{capital_local:,.0f} {mkt['currency'].split()[0]}`")
st.sidebar.write(f"**Célkeret (Max):** `{config.MAX_CAPITAL_HUF:,.0f} Ft`")
st.sidebar.write(f"**Max. bukó / kötés:** `{max_risk_huf:,.0f} Ft`")
st.sidebar.write(f"**Max. egyszerre futó pozíció:** `{config.MAX_POSITIONS} db`")
st.sidebar.write(f"**Time-Stop szabály:** `{config.TIME_STOP_DAYS} nap` (min. `+{config.TIME_STOP_MIN_PROFIT*100:.0f}%`)")

# ==========================================
# FŐ FELÜLET (3 FÜL)
# ==========================================
st.title(f"📈 Swingtrader Co-Pilot — {selected_market_name}")
main_tab1, main_tab2, main_tab3 = st.tabs((
    "🎯 Napi Long Co-Pilot",
    "🕰️ Időszakos Múlt, Devizahatás & Sokkok",
    "📉 Short Jelöltek & Méretező"
))

# ------------------------------------------
# 1. FÜL: NAPI LONG KERESKEDÉS & POZÍCIÓK
# ------------------------------------------
with main_tab1:
    st.subheader("1. Piaci Rezsim (Érdemes most Longot kereskedni?)")
    regime_data = analyze_market_regime(mkt["benchmarks"])
    if regime_data:
        cols = st.columns(len(regime_data))
        for idx, (ticker, data) in enumerate(regime_data.items()):
            with cols[idx]:
                st.info(f"**{ticker}** ({data['price']:,.2f})\n\n{data['regime']}\n\nSMA20 meredekség: `{data['slope']:.2f}%`")

    st.divider()
    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("2. Napi Long Jelöltek")
        custom_tickers = st.text_input(
            "Figyelt részvények (vesszővel elválasztva)",
            ", ".join(mkt["watchlist"]),
            key=f"wl_{selected_market_name}"
        )
        ticker_list = [x.strip().upper() for x in custom_tickers.split(",") if x.strip()]
        if st.button("🔍 Long Szkennelés futtatása", type="primary"):
            scan_watchlist.clear()
        df_scan = scan_watchlist(tuple(ticker_list))
        if not df_scan.empty:
            st.dataframe(df_scan.sort_values(by="Setup"), use_container_width=True, hide_index=True)

    with col_right:
        st.subheader("3. Long Pozícióméretező")
        default_sel = mkt["watchlist"][0]
        sel_ticker = st.text_input("Kiválasztott Long Ticker", default_sel, key=f"sel_{selected_market_name}").upper()
        pos_fx_pair, pos_ccy = get_ticker_fx_pair(sel_ticker, mkt["fx_ticker"])
        pos_fx_rate = get_fx_rate(pos_fx_pair, fx_rate)

        chart_df = get_chart_data(sel_ticker)
        last_px = float(chart_df["Close"].iloc[-1]) if not chart_df.empty else 100.0
        default_stop = round(last_px * 0.95, 2)
        step_val = 10.0 if last_px > 1000 else 1.0

        entry_price = st.number_input(
            f"Tervezett Long belépő ({pos_ccy})",
            min_value=0.1,
            value=round(last_px, 2),
            step=step_val,
            key=f"ent_{sel_ticker}"
        )
        stop_price = st.number_input(
            f"Stop-Loss szint ({pos_ccy})",
            min_value=0.05,
            value=default_stop,
            step=step_val,
            key=f"stp_{sel_ticker}"
        )

        if entry_price > stop_price:
            risk_per_share = entry_price - stop_price
            max_risk_in_pos_ccy = max_risk_huf / pos_fx_rate
            shares = int(max_risk_in_pos_ccy // risk_per_share)
            pos_value_local = shares * entry_price
            pos_value_huf = pos_value_local * pos_fx_rate
            st.success(f"**Vásárolható mennyiség: {shares} db** ({pos_ccy} elszámolás)")
            st.write(f"• Pozíció értéke: **{pos_value_huf:,.0f} Ft** (`{pos_value_local:,.2f} {pos_ccy}`)")
            st.write(f"• Tőke arányában: **{(pos_value_huf / capital_huf)*100:.1f}%**")
            st.write(f"• Kockáztatott összeg: **{shares * risk_per_share * pos_fx_rate:,.0f} Ft**")
            if pos_value_huf > capital_huf * 0.45:
                st.warning("⚠️ Egy pozícióba a tőkéd több mint 45%-át tennéd!")
        else:
            st.error("Long ügyletnél a belépő árnak nagyobbnak kell lennie a Stop-Loss árnál!")

    st.divider()
    st.subheader(f"📊 {sel_ticker} Long Grafikon & Stop-Loss Szintek")
    if not chart_df.empty:
        fig = go.Figure()
        fig.add_trace(go.Candlestick(
            x=chart_df.index, open=chart_df["Open"], high=chart_df["High"],
            low=chart_df["Low"], close=chart_df["Close"], name=sel_ticker
        ))
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["SMA20"], line=dict(color="royalblue", width=1.5), name="SMA 20"))
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["SMA50"], line=dict(color="orange", width=1.5), name="SMA 50"))
        fig.add_hline(y=entry_price, line_dash="dash", line_color="green", annotation_text=f"Long Belépő: {entry_price}")
        fig.add_hline(y=stop_price, line_dash="dash", line_color="red", annotation_text=f"Stop-Loss: {stop_price}")
        fig.update_layout(height=450, xaxis_rangeslider_visible=False, margin=dict(l=10, r=10, t=30, b=10), template="plotly_dark")
        st.plotly_chart(fig, use_container_width=True)

    st.divider()
    st.subheader("4. Aktív Long Pozíciók & Pajzs (Time-Stop + Hírradar)")
    default_positions = pd.DataFrame([
        {"Ticker": mkt["watchlist"][0], "Belépő": round(last_px, 2), "Belépés dátuma": "2026-12-01"}
    ])
    edited_df = st.data_editor(default_positions, num_rows="dynamic", use_container_width=True, key=f"ed_{selected_market_name}")

    active_count = len([r for _, r in edited_df.iterrows() if str(r.get("Ticker", "")).strip()])
    if active_count > config.MAX_POSITIONS:
        st.warning(f"⚠️ Figyelem: {active_count} aktív pozíciód van, ami meghaladja a maximumot ({config.MAX_POSITIONS} db)!")

    if st.button("🛡️ Pozíciók és Hírek ellenőrzése"):
        status_rows = [
            res for _, row in edited_df.iterrows()
            if str(row["Ticker"]).strip() and pd.notna(row["Belépő"]) and pd.notna(row["Belépés dátuma"])
            and (res := check_position_status(str(row["Ticker"]).strip().upper(), float(row["Belépő"]), row["Belépés dátuma"]))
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
    st.subheader(f"💻 Vezető Részvények Teljesítménye & Devizahatás ({selected_market_name})")

    col_it1, col_it2 = st.columns((2, 1))
    tech_options = list(mkt["top_tech"])
    selected_it = col_it1.multiselect(
        "Vizsgált részvények",
        tech_options,
        default=tech_options[:min(8, len(tech_options))],
        key=f"tech_{selected_market_name}"
    )
    sim_invest_huf = col_it2.number_input(
        "Szimulált befektetés részvényenként (Ft)",
        min_value=100_000,
        max_value=10_000_000,
        value=1_000_000,
        step=100_000
    )

    if selected_it and start_dt < end_dt:
        df_it = analyze_period_multicurrency(tuple(selected_it), mkt["fx_ticker"], start_dt, end_dt, sim_invest_huf)

        if not df_it.empty:
            st.dataframe(df_it.sort_values(by="Valós Hozam HUF (%)", ascending=False), use_container_width=True, hide_index=True)

            fig_fx = go.Figure()
            fig_fx.add_trace(go.Bar(x=df_it["Ticker"], y=df_it["Helyi Hozam (%)"], name="Helyi Devizás Hozam (%)", marker_color="#3b82f6"))
            fig_fx.add_trace(go.Bar(x=df_it["Ticker"], y=df_it["Valós Hozam HUF (%)"], name="Valós Hozam HUF-ban (%)", marker_color="#10b981"))
            fig_fx.update_layout(
                barmode="group",
                title=f"Helyi Devizás Hozam vs. Forintosított (HUF) Hozam ({start_dt} – {end_dt})",
                template="plotly_dark",
                height=400,
                margin=dict(l=10, r=10, t=40, b=10)
            )
            st.plotly_chart(fig_fx, use_container_width=True)

    st.divider()
# ==========================================
# OLDALSÁV (SIDEBAR)
# ==========================================
st.sidebar.title("🌍 Piac & Beállítások")
selected_market_name = st.sidebar.selectbox("Válassz tőzsdét / régiót:", tuple(MARKETS.keys()), index=0)
mkt = MARKETS[selected_market_name]

fx_rate = get_fx_rate(mkt["fx_ticker"], mkt["fallback_fx"])
if mkt["fx_ticker"]:
    st.sidebar.metric(f"Élő {mkt['currency'].split()[0]}/HUF", f"{fx_rate:.2f} Ft")
else:
    st.sidebar.metric("Elszámolási pénznem", "HUF (BÉT)")

capital_huf = st.sidebar.number_input(
    "Aktív tőke (HUF)",
    min_value=500_000,
    max_value=20_000_000,
    value=config.CURRENT_CAPITAL_HUF,
    step=150_000
)
capital_local = capital_huf / fx_rate
risk_pct = st.sidebar.slider("Max. kockázat / trade (%)", 0.5, 2.5, config.RISK_PER_TRADE_PCT * 100, 0.25) / 100
max_risk_huf = capital_huf * risk_pct

st.sidebar.divider()
if mkt["fx_ticker"]:
    st.sidebar.write(f"**Tőke helyi devizában:** `{capital_local:,.0f} {mkt['currency'].split()[0]}`")
st.sidebar.write(f"**Célkeret (Max):** `{config.MAX_CAPITAL_HUF:,.0f} Ft`")
st.sidebar.write(f"**Max. bukó / kötés:** `{max_risk_huf:,.0f} Ft`")
st.sidebar.write(f"**Max. egyszerre futó pozíció:** `{config.MAX_POSITIONS} db`")
st.sidebar.write(f"**Time-Stop szabály:** `{config.TIME_STOP_DAYS} nap` (min. `+{config.TIME_STOP_MIN_PROFIT*100:.0f}%`)")

# ==========================================
# FŐ FELÜLET (3 FÜL)
# ==========================================
st.title(f"📈 Swingtrader Co-Pilot — {selected_market_name}")
main_tab1, main_tab2, main_tab3 = st.tabs((
    "🎯 Napi Long Co-Pilot",
    "🕰️ Időszakos Múlt, Devizahatás & Sokkok",
    "📉 Short Jelöltek & Méretező"
))

# ------------------------------------------
# 1. FÜL: NAPI LONG KERESKEDÉS & POZÍCIÓK
# ------------------------------------------
with main_tab1:
    st.subheader("1. Piaci Rezsim (Érdemes most kereskedni?)")
    regime_data = analyze_market_regime(mkt["benchmarks"])
    if regime_data:
        cols = st.columns(len(regime_data))
        for idx, (ticker, data) in enumerate(regime_data.items()):
            with cols[idx]:
                st.info(f"**{ticker}** ({data['price']:,.2f})\n\n{data['regime']}\n\nSMA20 meredekség: `{data['slope']:.2f}%`")

    st.divider()
    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("2. Napi Long Swing Jelöltek")
        custom_tickers = st.text_input(
            "Figyelt részvények (vesszővel elválasztva)",
            ", ".join(mkt["watchlist"]),
            key=f"wl_{selected_market_name}"
        )
        ticker_list = [x.strip().upper() for x in custom_tickers.split(",") if x.strip()]
        if st.button("🔍 Long Szkennelés futtatása", type="primary"):
            scan_watchlist.clear()
        df_scan = scan_watchlist(tuple(ticker_list))
        if not df_scan.empty:
            st.dataframe(df_scan.sort_values(by="Setup"), use_container_width=True, hide_index=True)

    with col_right:
        st.subheader("3. Long Pozícióméretező")
        default_sel = mkt["watchlist"][0]
        sel_ticker = st.text_input("Kiválasztott Ticker (Long)", default_sel, key=f"sel_{selected_market_name}").upper()
        pos_fx_pair, pos_ccy = get_ticker_fx_pair(sel_ticker, mkt["fx_ticker"])
        pos_fx_rate = get_fx_rate(pos_fx_pair, fx_rate)

        chart_df = get_chart_data(sel_ticker)
        last_px = float(chart_df["Close"].iloc[-1]) if not chart_df.empty else 100.0
        default_stop = round(last_px * 0.95, 2)
        step_val = 10.0 if last_px > 1000 else 1.0

        entry_price = st.number_input(
            f"Tervezett Long belépő ({pos_ccy})",
            min_value=0.1,
            value=round(last_px, 2),
            step=step_val,
            key=f"ent_{sel_ticker}"
        )
        stop_price = st.number_input(
            f"Stop-Loss szint ({pos_ccy})",
            min_value=0.05,
            value=default_stop,
            step=step_val,
            key=f"stp_{sel_ticker}"
        )

        if entry_price > stop_price:
            risk_per_share = entry_price - stop_price
            max_risk_in_pos_ccy = max_risk_huf / pos_fx_rate
            shares = int(max_risk_in_pos_ccy // risk_per_share)
            pos_value_local = shares * entry_price
            pos_value_huf = pos_value_local * pos_fx_rate
            st.success(f"**Vásárolható mennyiség: {shares} db** ({pos_ccy} elszámolás)")
            st.write(f"• Pozíció értéke: **{pos_value_huf:,.0f} Ft** (`{pos_value_local:,.2f} {pos_ccy}`)")
            st.write(f"• Tőke arányában: **{(pos_value_huf / capital_huf)*100:.1f}%**")
            st.write(f"• Kockáztatott összeg: **{shares * risk_per_share * pos_fx_rate:,.0f} Ft**")
            if pos_value_huf > capital_huf * 0.45:
                st.warning("⚠️ Egy pozícióba a tőkéd több mint 45%-át tennéd!")
        else:
            st.error("Long ügyletnél a belépő árnak nagyobbnak kell lennie a Stop-Loss árnál!")

    st.divider()
    st.subheader(f"📊 {sel_ticker} Technikai Grafikon & Stop-Loss Szintek (Long)")
    if not chart_df.empty:
        fig = go.Figure()
        fig.add_trace(go.Candlestick(
            x=chart_df.index, open=chart_df["Open"], high=chart_df["High"],
            low=chart_df["Low"], close=chart_df["Close"], name=sel_ticker
        ))
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["SMA20"], line=dict(color="royalblue", width=1.5), name="SMA 20"))
        fig.add_trace(go.Scatter(x=chart_df.index, y=chart_df["SMA50"], line=dict(color="orange", width=1.5), name="SMA 50"))
        fig.add_hline(y=entry_price, line_dash="dash", line_color="green", annotation_text=f"Long Belépő: {entry_price}")
        fig.add_hline(y=stop_price, line_dash="dash", line_color="red", annotation_text=f"Stop-Loss: {stop_price}")
        fig.update_layout(height=450, xaxis_rangeslider_visible=False, margin=dict(l=10, r=10, t=30, b=10), template="plotly_dark")
        st.plotly_chart(fig, use_container_width=True)

    st.divider()
    st.subheader("4. Aktív Pozíciók & Pajzs (Time-Stop + Hírradar)")
    default_positions = pd.DataFrame([
        {"Ticker": mkt["watchlist"][0], "Belépő": round(last_px, 2), "Belépés dátuma": "2026-12-01"}
    ])
    edited_df = st.data_editor(default_positions, num_rows="dynamic", use_container_width=True, key=f"ed_{selected_market_name}")

    active_count = len([r for _, r in edited_df.iterrows() if str(r.get("Ticker", "")).strip()])
    if active_count > config.MAX_POSITIONS:
        st.warning(f"⚠️ Figyelem: {active_count} aktív pozíciód van, ami meghaladja a maximumot ({config.MAX_POSITIONS} db)!")

    if st.button("🛡️ Pozíciók és Hírek ellenőrzése"):
        status_rows = [
            res for _, row in edited_df.iterrows()
            if str(row["Ticker"]).strip() and pd.notna(row["Belépő"]) and pd.notna(row["Belépés dátuma"])
            and (res := check_position_status(str(row["Ticker"]).strip().upper(), float(row["Belépő"]), row["Belépés dátuma"]))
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
    st.subheader(f"💻 Vezető Részvények Teljesítménye & Devizahatás ({selected_market_name})")

    col_it1, col_it2 = st.columns((2, 1))
    tech_options = list(mkt["top_tech"])
    selected_it = col_it1.multiselect(
        "Vizsgált részvények",
        tech_options,
        default=tech_options[:min(8, len(tech_options))],
        key=f"tech_{selected_market_name}"
    )
    sim_invest_huf = col_it2.number_input(
        "Szimulált befektetés részvényenként (Ft)",
        min_value=100_000,
        max_value=10_000_000,
        value=1_000_000,
        step=100_000
    )

    if selected_it and start_dt < end_dt:
        df_it = analyze_period_multicurrency(tuple(selected_it), mkt["fx_ticker"], start_dt, end_dt, sim_invest_huf)

        if not df_it.empty:
            st.dataframe(df_it.sort_values(by="Valós Hozam HUF (%)", ascending=False), use_container_width=True, hide_index=True)

            fig_fx = go.Figure()
            fig_fx.add_trace(go.Bar(x=df_it["Ticker"], y=df_it["Helyi Hozam (%)"], name="Helyi Devizás Hozam (%)", marker_color="#3b82f6"))
            fig_fx.add_trace(go.Bar(x=df_it["Ticker"], y=df_it["Valós Hozam HUF (%)"], name="Valós Hozam HUF-ban (%)", marker_color="#10b981"))
            fig_fx.update_layout(
                barmode="group",
                title=f"Helyi Devizás Hozam vs. Forintosított (HUF) Hozam ({start_dt} – {end_dt})",
                template="plotly_dark",
                height=400,
                margin=dict(l=10, r=10, t=40, b=10)
            )
            st.plotly_chart(fig_fx, use_container_width=True)

    st.divider()
    st.subheader(f"⚡ Váratlan Esések & Kiugrások ({selected_market_name})")

    col_s1, col_s2 = st.columns(2)
    shock_threshold = col_s1.slider("Minimális egynapos elmozdulás (%)", 4.0, 20.0, 7.0, 0.5)

    if "USA" in selected_market_name:
        scan_limit = col_s2.selectbox("Vizsgált S&P 500 cégek száma", (100, 250, 503), index=0)
        shock_universe = fetch_sp500_all()[:scan_limit]
    else:
        shock_universe = mkt["shock_universe"]
        col_s2.info(f"Vizsgált részvények köre: **{len(shock_universe)} db** vezető régiós részvény")

    if st.button("⚡ Váratlan Kiugrások / Beszakadások keresése", type="primary"):
        with st.spinner("Történelmi adatok letöltése és elemzése..."):
            df_shocks = scan_market_shocks(tuple(shock_universe), start_dt, end_dt, min_daily_move_pct=shock_threshold)
            if not df_shocks.empty:
                c_up = len(df_shocks[df_shocks["Napi változás (%)"] > 0])
                c_down = len(df_shocks[df_shocks["Napi változás (%)"] < 0])
                st.write(f"**Találatok:** `{len(df_shocks)}` extrém kereskedési nap (**{c_up}** kiugrás | **{c_down}** beszakadás)")
                st.dataframe(df_shocks, use_container_width=True, hide_index=True)
            else:
                st.info("Nem volt ekkora napi elmozdulás a kiválasztott időszakban.")

# ------------------------------------------
# 3. FÜL: SHORT JELÖLTEK & MÉRETEZŐ
# ------------------------------------------
with main_tab3:
    st.warning("⚠️ **Short kockázati emlékeztető:** Esésre játszó (Short) ügyleteknél a Stop-Loss mindig a belépő ár **felett** van, és ellenőrizd az IBKR-ben a részvény kölcsönözhetőségét (Shortable) és kamatát (Borrow Fee)!")

    col_sh_left, col_sh_right = st.columns(2)
    with col_sh_left:
        st.subheader("1. Napi Short Jelöltek")
        short_tickers_input = st.text_input(
            "Shortra vizsgált részvények",
            ", ".join(mkt["watchlist"]),
            key=f"sh_wl_{selected_market_name}"
        )
        short_ticker_list = [x.strip().upper() for x in short_tickers_input.split(",") if x.strip()]
        if st.button("🔍 Short Szkennelés futtatása", type="primary"):
            scan_short_watchlist.clear()
        df_short_scan = scan_short_watchlist(tuple(short_ticker_list))
        if not df_short_scan.empty:
            st.dataframe(df_short_scan.sort_values(by="Short Setup"), use_container_width=True, hide_index=True)

    with col_sh_right:
        st.subheader("2. Short Pozícióméretező (Fordított Stop)")
        sh_default = mkt["watchlist"][0]
        sh_ticker = st.text_input("Kiválasztott Ticker (Short)", sh_default, key=f"sh_sel_{selected_market_name}").upper()
        sh_fx_pair, sh_ccy = get_ticker_fx_pair(sh_ticker, mkt["fx_ticker"])
        sh_fx_rate = get_fx_rate(sh_fx_pair, fx_rate)

        sh_chart_df = get_chart_data(sh_ticker)
        sh_last_px = float(sh_chart_df["Close"].iloc[-1]) if not sh_chart_df.empty else 100.0
        sh_default_stop = round(sh_last_px * 1.05, 2)
        sh_step = 10.0 if sh_last_px > 1000 else 1.0

        sh_entry = st.number_input(
            f"Tervezett Short belépő ({sh_ccy})",
            min_value=0.1,
            value=round(sh_last_px, 2),
            step=sh_step,
            key=f"sh_ent_{sh_ticker}"
        )
        sh_stop = st.number_input(
            f"Stop-Loss szint a belépő FELETT ({sh_ccy})",
            min_value=0.1,
            value=sh_default_stop,
            step=sh_step,
            key=f"sh_stp_{sh_ticker}"
        )

        if sh_stop > sh_entry:
            sh_risk_per_share = sh_stop - sh_entry
            sh_max_risk_ccy = max_risk_huf / sh_fx_rate
            sh_shares = int(sh_max_risk_ccy // sh_risk_per_share)
            sh_pos_local = sh_shares * sh_entry
            sh_pos_huf = sh_pos_local * sh_fx_rate
            st.success(f"**Shortolható mennyiség: {sh_shares} db** ({sh_ccy} elszámolás)")
            st.write(f"• Pozíció értéke: **{sh_pos_huf:,.0f} Ft** (`{sh_pos_local:,.2f} {sh_ccy}`)")
            st.write(f"• Tőke arányában: **{(sh_pos_huf / capital_huf)*100:.1f}%**")
            st.write(f"• Kockáztatott összeg (Stop esetén): **{sh_shares * sh_risk_per_share * sh_fx_rate:,.0f} Ft**")
            if sh_pos_huf > capital_huf * 0.45:
                st.warning("⚠️ Egy short pozícióba a tőkéd több mint 45%-át tennéd!")
        else:
            st.error("Short ügyletnél a Stop-Loss szintnek NAGYOBBNAK kell lennie a belépő árnál!")

    st.divider()
    st.subheader(f"📊 {sh_ticker} Technikai Grafikon & Short Stop-Loss")
    if not sh_chart_df.empty:
        fig_sh = go.Figure()
        fig_sh.add_trace(go.Candlestick(
            x=sh_chart_df.index, open=sh_chart_df["Open"], high=sh_chart_df["High"],
            low=sh_chart_df["Low"], close=sh_chart_df["Close"], name=sh_ticker
        ))
        fig_sh.add_trace(go.Scatter(x=sh_chart_df.index, y=sh_chart_df["SMA20"], line=dict(color="royalblue", width=1.5), name="SMA 20"))
        fig_sh.add_trace(go.Scatter(x=sh_chart_df.index, y=sh_chart_df["SMA50"], line=dict(color="orange", width=1.5), name="SMA 50"))
        fig_sh.add_hline(y=sh_entry, line_dash="dash", line_color="green", annotation_text=f"Short Belépő: {sh_entry}")
        fig_sh.add_hline(y=sh_stop, line_dash="dash", line_color="red", annotation_text=f"Stop-Loss: {sh_stop}")
        fig_sh.update_layout(height=450, xaxis_rangeslider_visible=False, margin=dict(l=10, r=10, t=30, b=10), template="plotly_dark")
        st.plotly_chart(fig_sh, use_container_width=True)
