"""Streamlit feature flag management dashboard."""
import sys
import sqlite3
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent))

DB = Path(__file__).parent.parent / "flags.db"

st.set_page_config(page_title="AI Feature Flags", page_icon="🚩", layout="wide")
st.title("AI Feature Flag Dashboard")


# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------

def _conn():
    return sqlite3.connect(DB)


def _all_flags() -> list[dict]:
    if not DB.exists():
        return []
    c = _conn()
    rows = c.execute(
        "SELECT key, status, rollout_pct, quality_threshold, paused_reason, created_at FROM flags ORDER BY created_at DESC"
    ).fetchall()
    c.close()
    return [
        {
            "key": r[0],
            "status": r[1],
            "rollout_pct": r[2],
            "quality_threshold": r[3],
            "paused_reason": r[4],
            "created_at": r[5],
        }
        for r in rows
    ]


def _quality_series(flag_key: str) -> list[dict]:
    c = _conn()
    rows = c.execute(
        """SELECT ts, variant, quality_score FROM observations
           WHERE flag_key=? ORDER BY id ASC""",
        (flag_key,),
    ).fetchall()
    c.close()
    return [{"ts": r[0], "variant": r[1], "score": r[2]} for r in rows]


def _rollout_events(flag_key: str) -> list[dict]:
    c = _conn()
    rows = c.execute(
        "SELECT ts, event, from_pct, to_pct, reason FROM rollout_events WHERE flag_key=? ORDER BY id DESC LIMIT 20",
        (flag_key,),
    ).fetchall()
    c.close()
    return [{"ts": r[0], "event": r[1], "from_pct": r[2], "to_pct": r[3], "reason": r[4]} for r in rows]


def _avg_quality(flag_key: str) -> dict[str, float]:
    c = _conn()
    rows = c.execute(
        "SELECT variant, AVG(quality_score) FROM observations WHERE flag_key=? GROUP BY variant",
        (flag_key,),
    ).fetchall()
    c.close()
    return {r[0]: round(r[1], 4) for r in rows if r[1] is not None}


def _audit_events(n: int = 30) -> list[dict]:
    c = _conn()
    try:
        rows = c.execute(
            "SELECT ts, flag_key, event_type, old_value, new_value, triggered_by, reason FROM flag_events ORDER BY id DESC LIMIT ?",
            (n,),
        ).fetchall()
    except sqlite3.OperationalError:
        rows = []
    c.close()
    return [{"ts": r[0], "flag": r[1], "event": r[2], "old": r[3], "new": r[4], "by": r[5], "reason": r[6]} for r in rows]


# ---------------------------------------------------------------------------
# Mutations
# ---------------------------------------------------------------------------

def _pause_flag(key: str):
    c = _conn()
    c.execute("UPDATE flags SET status='paused' WHERE key=?", (key,))
    c.execute(
        "INSERT INTO rollout_events(ts,flag_key,event,from_pct,to_pct,reason) VALUES(datetime('now'),?,'pause',?,?,'manual pause via dashboard')",
        (key, c.execute("SELECT rollout_pct FROM flags WHERE key=?", (key,)).fetchone()[0], 0),
    )
    c.commit()
    c.close()
    _try_audit(key, "paused", triggered_by="dashboard")


def _resume_flag(key: str):
    c = _conn()
    c.execute("UPDATE flags SET status='active', paused_reason=NULL WHERE key=?", (key,))
    c.execute(
        "INSERT INTO rollout_events(ts,flag_key,event,from_pct,to_pct,reason) VALUES(datetime('now'),?,'resume',0,?,'manual resume via dashboard')",
        (key, c.execute("SELECT rollout_pct FROM flags WHERE key=?", (key,)).fetchone()[0]),
    )
    c.commit()
    c.close()
    _try_audit(key, "resumed", triggered_by="dashboard")


def _set_rollout(key: str, pct: float, old_pct: float):
    c = _conn()
    c.execute("UPDATE flags SET rollout_pct=? WHERE key=?", (pct, key))
    c.execute(
        "INSERT INTO rollout_events(ts,flag_key,event,from_pct,to_pct,reason) VALUES(datetime('now'),?,'update',?,?,'slider adjustment via dashboard')",
        (key, old_pct, pct),
    )
    c.commit()
    c.close()
    _try_audit(key, "rollout_changed", old_value=old_pct, new_value=pct, triggered_by="dashboard")


def _try_audit(flag_key, event_type, old_value=None, new_value=None, triggered_by="system"):
    try:
        from audit_log import log_event
        log_event(flag_key, event_type, old_value=old_value, new_value=new_value, triggered_by=triggered_by)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Sidebar: create a new flag
# ---------------------------------------------------------------------------

with st.sidebar:
    st.header("Create Flag")
    new_key = st.text_input("Flag key", placeholder="my-new-model")
    new_pct = st.slider("Initial rollout %", 0, 100, 0, key="new_pct")
    new_thresh = st.number_input("Quality threshold", 0.0, 1.0, 0.85, 0.01)
    shadow = st.checkbox("Shadow mode (run but don't expose)")
    if st.button("Create Flag", type="primary"):
        if new_key:
            try:
                from flags import create_flag
                create_flag(new_key, new_pct, new_thresh, shadow)
                _try_audit(new_key, "created", new_value={"rollout_pct": new_pct, "threshold": new_thresh}, triggered_by="dashboard")
                st.success(f"Created '{new_key}'")
                st.rerun()
            except Exception as e:
                st.error(str(e))
        else:
            st.warning("Enter a flag key")

    st.divider()
    st.caption("Refresh to see latest data.")
    if st.button("Refresh"):
        st.rerun()


# ---------------------------------------------------------------------------
# Main: flag list
# ---------------------------------------------------------------------------

if not DB.exists():
    st.info("No flags database found. Run the FastAPI service first: `python src/main.py`")
    st.stop()

flags = _all_flags()

if not flags:
    st.info("No flags yet. Create one using the sidebar.")
    st.stop()

# Summary metrics row
total = len(flags)
active = sum(1 for f in flags if f["status"] == "active")
paused = sum(1 for f in flags if f["status"] == "paused")
rolled_back = sum(1 for f in flags if f["status"] == "rolled_back")

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Flags", total)
m2.metric("Active", active)
m3.metric("Paused", paused)
m4.metric("Rolled Back", rolled_back)

st.divider()
st.subheader("All Flags")

for flag in flags:
    key = flag["key"]
    status = flag["status"]
    rollout = flag["rollout_pct"]

    status_badge = {"active": "🟢 active", "paused": "🟡 paused", "rolled_back": "🔴 rolled back"}.get(status, status)

    with st.expander(f"**{key}** — {status_badge} — rollout {rollout:.0f}%", expanded=(status != "active")):

        # --- Quality summary ---
        avg_q = _avg_quality(key)
        exp_q = avg_q.get("experimental")
        base_q = avg_q.get("baseline")

        col_info, col_ctrl = st.columns([3, 1])

        with col_info:
            qc1, qc2, qc3 = st.columns(3)
            qc1.metric("Rollout", f"{rollout:.0f}%")
            qc2.metric("Experimental Quality", f"{exp_q:.3f}" if exp_q else "N/A")
            qc3.metric(
                "vs Baseline",
                f"{exp_q - base_q:+.3f}" if (exp_q and base_q) else "N/A",
                delta_color="normal" if (exp_q and base_q and exp_q >= base_q) else "inverse",
            )
            if flag["paused_reason"]:
                st.warning(f"Reason: {flag['paused_reason']}")

        with col_ctrl:
            if status == "active":
                if st.button("Pause", key=f"pause_{key}"):
                    _pause_flag(key)
                    st.rerun()
            else:
                if st.button("Resume", key=f"resume_{key}"):
                    _resume_flag(key)
                    st.rerun()

        # Rollout slider
        new_pct = st.slider(
            "Rollout %",
            min_value=0,
            max_value=100,
            value=int(rollout),
            key=f"slider_{key}",
            disabled=(status != "active"),
        )
        if new_pct != int(rollout) and status == "active":
            if st.button(f"Apply {new_pct}%", key=f"apply_{key}"):
                _set_rollout(key, float(new_pct), rollout)
                st.rerun()

        # Quality chart
        series = _quality_series(key)
        if series:
            import pandas as pd
            df = pd.DataFrame(series)
            df["ts"] = pd.to_datetime(df["ts"])
            exp_df = df[df["variant"] == "experimental"][["ts", "score"]].rename(columns={"score": "experimental"})
            base_df = df[df["variant"] == "baseline"][["ts", "score"]].rename(columns={"score": "baseline"})
            chart_df = pd.merge(exp_df, base_df, on="ts", how="outer").sort_values("ts").set_index("ts")
            st.line_chart(chart_df, height=180)
        else:
            st.caption("No observations recorded yet.")

        # Rollout event log
        events = _rollout_events(key)
        if events:
            st.caption("Rollout Event Log")
            for ev in events:
                icon = {"rollback": "🔴", "pause": "🟡", "resume": "🟢", "update": "🔵"}.get(ev["event"], "•")
                st.caption(f"{icon} {ev['ts']} | {ev['event']} {ev['from_pct']:.0f}% → {ev['to_pct']:.0f}% | {ev['reason'] or ''}")

st.divider()
st.subheader("Recent Audit Events")
audit = _audit_events(20)
if audit:
    import pandas as pd
    st.dataframe(
        pd.DataFrame(audit),
        use_container_width=True,
        hide_index=True,
    )
else:
    st.caption("No audit events yet. Run the audit_log module or interact with flags above.")
