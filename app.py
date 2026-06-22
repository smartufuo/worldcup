
import pandas as pd
import numpy as np
import streamlit as st
from pathlib import Path
from datetime import date

APP_DIR = Path(__file__).parent
DATA_DIR = APP_DIR / "data"
MISSING = "not enough data"

st.set_page_config(page_title="World Cup 2026 Data App", page_icon="⚽", layout="wide")

CSS = """
<style>
.metric-card {border:1px solid #e6e6e6;border-radius:14px;padding:14px;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.04);}
.green {background:#d8f3dc;color:#0b5d1e;font-weight:700;border-radius:10px;padding:3px 8px;display:inline-block;}
.yellow {background:#fff3bf;color:#7a5a00;font-weight:700;border-radius:10px;padding:3px 8px;display:inline-block;}
.red {background:#ffd6d6;color:#8f1010;font-weight:700;border-radius:10px;padding:3px 8px;display:inline-block;}
.small {font-size:0.86rem;color:#666;}
.audit {font-size:0.84rem; color:#444;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

@st.cache_data
def load_preloaded():
    return pd.read_csv(DATA_DIR / "preloaded_team_summary.csv")

@st.cache_data
def load_sources():
    return pd.read_csv(DATA_DIR / "source_log_preloaded.csv")

summary = load_preloaded()
sources = load_sources()

numeric_cols = [
    'sample_size','win_pct','draw_pct','loss_pct','gf_per_match','ga_per_match','avg_goals','btts_pct',
    'corners_for','corners_against','corners_total','cards_for','cards_against','cards_total',
    'possession_pct','shots_per_match','shots_on_target'
]
for col in numeric_cols:
    if col in summary.columns:
        summary[col] = pd.to_numeric(summary[col], errors='coerce')

def v(x, suffix=""):
    if pd.isna(x) or x == "":
        return MISSING
    if isinstance(x, (int, float, np.integer, np.floating)):
        if float(x).is_integer():
            return f"{int(x)}{suffix}"
        return f"{x:.2f}{suffix}".rstrip('0').rstrip('.')
    return str(x)

def pct(x): return v(x, "%")

def gfga(row):
    if pd.isna(row.get('gf_per_match')) or pd.isna(row.get('ga_per_match')):
        return MISSING
    return f"{v(row['gf_per_match'])} / {v(row['ga_per_match'])}"

def wdl(row):
    if pd.isna(row.get('win_pct')) or pd.isna(row.get('draw_pct')) or pd.isna(row.get('loss_pct')):
        return MISSING
    return f"{pct(row['win_pct'])} / {pct(row['draw_pct'])} / {pct(row['loss_pct'])}"

def color_for_prob(row):
    if pd.isna(row.get('win_pct')): return 'yellow'
    if row['win_pct'] >= 60: return 'green'
    if row['win_pct'] >= 35: return 'yellow'
    return 'red'

def quality_label(q):
    if q == 'partial_public_summary': return 'Partial public sample'
    if q == 'exact_last20_from_upload': return 'Exact latest 20'
    return MISSING

def prep_display(df):
    out = pd.DataFrame()
    out['Team'] = df['team']
    out['Group'] = df['group']
    out['Confed.'] = df['confederation']
    out['Estimated W/D/L'] = df.apply(wdl, axis=1)
    out['GF/GA per match'] = df.apply(gfga, axis=1)
    out['O/U 2.5 trend'] = df['over25_trend'].fillna(MISSING)
    out['BTTS'] = df['btts_pct'].apply(pct)
    out['Corners For/Against'] = df.apply(lambda r: f"{v(r.get('corners_for'))} / {v(r.get('corners_against'))}", axis=1)
    out['Corner line'] = df['corner_line_suggestion'].fillna(MISSING)
    out['Cards For/Against'] = df.apply(lambda r: f"{v(r.get('cards_for'))} / {v(r.get('cards_against'))}", axis=1)
    out['Cards line'] = df['cards_line_suggestion'].fillna(MISSING)
    out['Possession'] = df['possession_pct'].apply(pct)
    out['Shots on target'] = df['shots_on_target'].apply(v)
    out['Last 5'] = df['last5_form'].fillna(MISSING)
    out['Hot data point'] = df['hot_data'].fillna(MISSING)
    out['Coverage'] = df.apply(lambda r: f"{int(r['sample_size'])}/20 | {quality_label(r['data_quality'])}" if not pd.isna(r['sample_size']) else MISSING, axis=1)
    return out

def style_table(df_display, raw):
    def color_row(row):
        idx = row.name
        c = color_for_prob(raw.iloc[idx])
        bg = {'green':'#d8f3dc','yellow':'#fff3bf','red':'#ffd6d6'}[c]
        return [f'background-color: {bg}' if col == 'Estimated W/D/L' else '' for col in row.index]
    return df_display.style.apply(color_row, axis=1)

def compute_from_matches(matches):
    required = {'date','team','opponent','official','goals_for','goals_against'}
    missing = required - set(matches.columns)
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")
    df = matches.copy()
    df['date'] = pd.to_datetime(df['date'], errors='coerce')
    df['official_bool'] = df['official'].astype(str).str.lower().isin(['true','1','yes','y','official'])
    df = df[df['official_bool']].sort_values(['team','date'], ascending=[True,False])
    results=[]
    for team, g in df.groupby('team'):
        g = g.head(20).copy()
        if g.empty: continue
        gf = pd.to_numeric(g['goals_for'], errors='coerce')
        ga = pd.to_numeric(g['goals_against'], errors='coerce')
        wins = (gf > ga).mean()*100
        draws = (gf == ga).mean()*100
        losses = (gf < ga).mean()*100
        avg_goals = (gf + ga).mean()
        btts = ((gf > 0) & (ga > 0)).mean()*100
        last5 = []
        for a,b in zip(gf.head(5), ga.head(5)):
            if pd.isna(a) or pd.isna(b): last5.append('?')
            elif a>b: last5.append('W')
            elif a==b: last5.append('D')
            else: last5.append('L')
        def m(col):
            return pd.to_numeric(g[col], errors='coerce').mean() if col in g.columns else np.nan
        cf, ca = m('corners_for'), m('corners_against')
        ctf = cf + ca if not pd.isna(cf) and not pd.isna(ca) else np.nan
        cards_f, cards_a = m('cards_for'), m('cards_against')
        cards_t = cards_f + cards_a if not pd.isna(cards_f) and not pd.isna(cards_a) else np.nan
        source_portal = g['source_portal'].dropna().astype(str).iloc[0] if 'source_portal' in g and len(g['source_portal'].dropna()) else 'CSV upload'
        source_url = g['source_url'].dropna().astype(str).iloc[0] if 'source_url' in g and len(g['source_url'].dropna()) else ''
        hot = f"Scored in {(gf>0).sum()} of {len(g)} matches" if gf.notna().all() else MISSING
        results.append({
            'team':team, 'group':'', 'confederation':'', 'sample_size':len(g),
            'coverage_note':'Exact match-level CSV uploaded by user; latest official matches sorted newest to oldest.',
            'source_portal':source_portal, 'source_url':source_url, 'consulted_date':str(date.today()),
            'win_pct':wins, 'draw_pct':draws, 'loss_pct':losses,
            'gf_per_match':gf.mean(), 'ga_per_match':ga.mean(), 'avg_goals':avg_goals,
            'over25_trend':'Over 2.5' if avg_goals >= 2.75 else 'Under 2.5',
            'btts_pct':btts, 'corners_for':cf, 'corners_against':ca, 'corners_total':ctf,
            'corner_line_suggestion':'Over 9.5' if not pd.isna(ctf) and ctf >= 9.5 else ('Under 9.5' if not pd.isna(ctf) else MISSING),
            'cards_for':cards_f, 'cards_against':cards_a, 'cards_total':cards_t,
            'cards_line_suggestion':'Over 3.5' if not pd.isna(cards_t) and cards_t >= 3.5 else ('Under 3.5' if not pd.isna(cards_t) else MISSING),
            'possession_pct':m('possession_pct'), 'shots_per_match':np.nan, 'shots_on_target':m('shots_on_target'),
            'last5_form':'-'.join(last5), 'hot_data':hot, 'strongest_metric':hot,
            'data_quality':'exact_last20_from_upload'
        })
    return pd.DataFrame(results)

st.title("⚽ World Cup 2026 — Data App With No Invented Numbers")
st.caption("Preloaded team-by-team profiles plus strict CSV mode for exact latest-20 official-match calculations.")

st.info("Estimated W/D/L probabilities are form-based proxies from the available sample. They are not official FIFA probabilities or betting odds. If a metric is not publicly verified, the app displays 'not enough data'.")

with st.expander("Color legend", expanded=True):
    st.markdown("🟩 **Green** = favorable / strong win signal · 🟨 **Yellow** = neutral / draw / mixed signal · 🟥 **Red** = negative / loss signal")

tab_team, tab_block, tab_top, tab_upload, tab_sources = st.tabs(["Individual profile", "By group/confederation", "Top picks", "Exact latest-20 CSV", "Sources and audit"])

with tab_team:
    c1,c2,c3 = st.columns([1,1,2])
    with c1:
        conf = st.selectbox("Confederation", ['All'] + sorted(summary['confederation'].dropna().unique().tolist()))
    dff = summary if conf == 'All' else summary[summary['confederation'] == conf]
    with c2:
        group = st.selectbox("Group", ['All'] + sorted(dff['group'].dropna().unique().tolist()))
    dff = dff if group == 'All' else dff[dff['group'] == group]
    with c3:
        team = st.selectbox("Team", sorted(dff['team'].tolist()))
    row = summary[summary['team'] == team].iloc[0]

    st.subheader(f"{team} — Group {row['group']} · {row['confederation']}")
    cols = st.columns(5)
    cols[0].metric("Estimated W/D/L", wdl(row))
    cols[1].metric("GF/GA per match", gfga(row))
    cols[2].metric("O/U 2.5", row['over25_trend'] if pd.notna(row['over25_trend']) else MISSING)
    cols[3].metric("BTTS", pct(row['btts_pct']))
    cols[4].metric("Coverage", f"{int(row['sample_size'])}/20")
    cols2 = st.columns(5)
    cols2[0].metric("Corners F/A", f"{v(row['corners_for'])} / {v(row['corners_against'])}")
    cols2[1].metric("Cards F/A", f"{v(row['cards_for'])} / {v(row['cards_against'])}")
    cols2[2].metric("Possession", pct(row['possession_pct']))
    cols2[3].metric("Shots on target", v(row['shots_on_target']))
    cols2[4].metric("Last 5", row['last5_form'] if pd.notna(row['last5_form']) else MISSING)
    st.markdown(f"### 🔥 Hot data point: **{row['hot_data']}**")
    st.markdown(f"<p class='audit'><b>Source:</b> {row['source_portal']} · consulted {row['consulted_date']} · <a href='{row['source_url']}' target='_blank'>open source</a><br><b>Coverage note:</b> {row['coverage_note']}</p>", unsafe_allow_html=True)
    st.dataframe(prep_display(summary[summary['team'] == team]), use_container_width=True, hide_index=True)

with tab_block:
    mode = st.radio("View by", ["Group", "Confederation"], horizontal=True)
    if mode == "Group":
        selected = st.selectbox("Group", sorted(summary['group'].dropna().unique()))
        block = summary[summary['group'] == selected].reset_index(drop=True)
    else:
        selected = st.selectbox("Confederation", sorted(summary['confederation'].dropna().unique()))
        block = summary[summary['confederation'] == selected].reset_index(drop=True)
    st.subheader(f"Block: {mode} {selected}")
    display = prep_display(block)
    st.dataframe(style_table(display, block), use_container_width=True, hide_index=True)

with tab_top:
    df = summary.copy()
    df['gd'] = df['gf_per_match'] - df['ga_per_match']
    df['form_score'] = df['win_pct'].fillna(0)*0.55 + df['gd'].fillna(0)*18 + df['gf_per_match'].fillna(0)*6 - df['loss_pct'].fillna(0)*0.15
    top = df.sort_values('form_score', ascending=False).head(12).reset_index(drop=True)
    st.subheader("Top picks ranking — best available public form")
    cols = ['team','group','confederation','win_pct','gf_per_match','ga_per_match','avg_goals','over25_trend','hot_data','source_portal','consulted_date']
    st.dataframe(top[cols].rename(columns={'team':'Team','group':'Group','confederation':'Confed.','win_pct':'W%','gf_per_match':'GF','ga_per_match':'GA','avg_goals':'Total goals','over25_trend':'O/U pick','hot_data':'Most playable data point','source_portal':'Source','consulted_date':'Consulted'}), use_container_width=True, hide_index=True)
    st.caption("Heuristic ranking: combines W%, GF-GA difference, attacking production, and low loss rate. It is not an official model or guaranteed betting advice.")

with tab_upload:
    st.subheader("Strict mode: upload official match-level CSV")
    st.write("To satisfy 'latest 20 official matches, newest to oldest' exactly, upload match-level data from FBref, SofaScore, WhoScored, FootyStats, FlashScore, or a licensed API. The app only uses official=True and calculates a maximum of 20 matches per team.")
    st.download_button("Download matches_template.csv", (DATA_DIR / 'matches_template.csv').read_bytes(), file_name='matches_template.csv', mime='text/csv')
    uploaded = st.file_uploader("Upload match CSV", type=['csv'])
    if uploaded:
        try:
            matches = pd.read_csv(uploaded)
            exact = compute_from_matches(matches)
            if exact.empty:
                st.warning("No valid official matches were found in the CSV.")
            else:
                st.success("Exact CSV calculation complete.")
                st.dataframe(prep_display(exact.reset_index(drop=True)), use_container_width=True, hide_index=True)
                st.download_button("Download calculated summary", exact.to_csv(index=False).encode('utf-8'), file_name='computed_latest20_summary.csv', mime='text/csv')
        except Exception as e:
            st.error(str(e))

with tab_sources:
    st.subheader("Preloaded sources and audit log")
    st.write("Each team has its own source/profile. Locked or unavailable portal fields remain 'not enough data'.")
    st.dataframe(sources, use_container_width=True, hide_index=True)
    c1,c2 = st.columns(2)
    c1.download_button("Download preloaded_team_summary.csv", (DATA_DIR / 'preloaded_team_summary.csv').read_bytes(), file_name='preloaded_team_summary.csv', mime='text/csv')
    c2.download_button("Download source_log_preloaded.csv", (DATA_DIR / 'source_log_preloaded.csv').read_bytes(), file_name='source_log_preloaded.csv', mime='text/csv')
