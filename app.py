import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st


DATA_DIR = Path("data")
DATA_FILE = DATA_DIR / "tournament.json"


DEFAULT_TIEBREAKERS = [
    "Kemenangan",
    "Poin pertandingan",
    "Rasio set",
    "Rasio poin",
    "Nama tim",
]


def empty_state() -> dict[str, Any]:
    return {
        "name": "Turnamen Bola Voli Desa",
        "points_win": 3,
        "points_loss": 0,
        "avoid_rematch": True,
        "teams": [],
        "rounds": [],
    }


def load_state() -> dict[str, Any]:
    if not DATA_FILE.exists():
        return empty_state()

    with DATA_FILE.open("r", encoding="utf-8") as handle:
        state = json.load(handle)

    base = empty_state()
    base.update(state)
    return base


def save_state(state: dict[str, Any]) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    with DATA_FILE.open("w", encoding="utf-8") as handle:
        json.dump(state, handle, ensure_ascii=False, indent=2)


def normalize_name(name: str) -> str:
    return " ".join(name.strip().split())


def make_team(name: str, seed: int) -> dict[str, Any]:
    return {"id": f"team_{random.randint(100000, 999999)}", "name": name, "seed": seed}


def team_name_map(state: dict[str, Any]) -> dict[str, str]:
    names = {team["id"]: team["name"] for team in state["teams"]}
    names["BYE"] = "BYE"
    return names


def played_pairs(state: dict[str, Any]) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for round_data in state["rounds"]:
        for match in round_data["matches"]:
            home = match["home"]
            away = match["away"]
            if home != "BYE" and away != "BYE":
                pairs.add(tuple(sorted((home, away))))
    return pairs


@dataclass
class TeamStats:
    team_id: str
    name: str
    seed: int
    played: int = 0
    wins: int = 0
    losses: int = 0
    match_points: int = 0
    sets_for: int = 0
    sets_against: int = 0
    points_for: int = 0
    points_against: int = 0
    byes: int = 0

    @property
    def set_ratio(self) -> float:
        if self.sets_against == 0:
            return float(self.sets_for)
        return self.sets_for / self.sets_against

    @property
    def point_ratio(self) -> float:
        if self.points_against == 0:
            return float(self.points_for)
        return self.points_for / self.points_against


def parse_set_scores(score_text: str) -> tuple[int, int, int, int] | None:
    text = score_text.strip()
    if not text:
        return None

    home_sets = 0
    away_sets = 0
    home_points = 0
    away_points = 0

    for raw_part in text.replace("\n", ",").split(","):
        part = raw_part.strip()
        if not part:
            continue

        delimiter = "-" if "-" in part else ":"
        if delimiter not in part:
            return None

        left, right = part.split(delimiter, 1)
        if not left.strip().isdigit() or not right.strip().isdigit():
            return None

        home = int(left)
        away = int(right)
        if home == away:
            return None

        home_points += home
        away_points += away
        if home > away:
            home_sets += 1
        else:
            away_sets += 1

    if home_sets == away_sets:
        return None

    return home_sets, away_sets, home_points, away_points


def match_result(match: dict[str, Any]) -> tuple[int, int, int, int] | None:
    if match["home"] == "BYE" or match["away"] == "BYE":
        return 1, 0, 0, 0
    return parse_set_scores(match.get("score", ""))


def standings(state: dict[str, Any]) -> list[TeamStats]:
    stats = {
        team["id"]: TeamStats(team_id=team["id"], name=team["name"], seed=team["seed"])
        for team in state["teams"]
    }

    for round_data in state["rounds"]:
        for match in round_data["matches"]:
            home = match["home"]
            away = match["away"]
            result = match_result(match)

            if home == "BYE" and away in stats:
                stats[away].byes += 1
                stats[away].wins += 1
                stats[away].match_points += state["points_win"]
                continue

            if away == "BYE" and home in stats:
                stats[home].byes += 1
                stats[home].wins += 1
                stats[home].match_points += state["points_win"]
                continue

            if result is None or home not in stats or away not in stats:
                continue

            home_sets, away_sets, home_points, away_points = result
            home_stats = stats[home]
            away_stats = stats[away]

            home_stats.played += 1
            away_stats.played += 1
            home_stats.sets_for += home_sets
            home_stats.sets_against += away_sets
            away_stats.sets_for += away_sets
            away_stats.sets_against += home_sets
            home_stats.points_for += home_points
            home_stats.points_against += away_points
            away_stats.points_for += away_points
            away_stats.points_against += home_points

            if home_sets > away_sets:
                home_stats.wins += 1
                away_stats.losses += 1
                home_stats.match_points += state["points_win"]
                away_stats.match_points += state["points_loss"]
            else:
                away_stats.wins += 1
                home_stats.losses += 1
                away_stats.match_points += state["points_win"]
                home_stats.match_points += state["points_loss"]

    return sorted(
        stats.values(),
        key=lambda item: (
            -item.wins,
            -item.match_points,
            -item.set_ratio,
            -item.point_ratio,
            item.name.lower(),
        ),
    )


def standings_frame(state: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for rank, item in enumerate(standings(state), start=1):
        rows.append(
            {
                "Peringkat": rank,
                "Tim": item.name,
                "Main": item.played,
                "Menang": item.wins,
                "Kalah": item.losses,
                "Poin": item.match_points,
                "Set": f"{item.sets_for}-{item.sets_against}",
                "Rasio Set": round(item.set_ratio, 3),
                "Poin Bola": f"{item.points_for}-{item.points_against}",
                "Rasio Poin": round(item.point_ratio, 3),
                "Bye": item.byes,
            }
        )
    return pd.DataFrame(rows)


def pairing_history_frame(state: dict[str, Any]) -> pd.DataFrame:
    names = team_name_map(state)
    rows = []

    for round_data in state["rounds"]:
        for index, match in enumerate(round_data["matches"], start=1):
            home_name = names.get(match["home"], "Tim dihapus")
            away_name = names.get(match["away"], "Tim dihapus")
            is_bye = match["home"] == "BYE" or match["away"] == "BYE"
            score = match.get("score", "")

            if is_bye:
                bye_team = away_name if match["home"] == "BYE" else home_name
                pairing = f"{bye_team} mendapat BYE"
                status = "BYE"
                score_display = "-"
            else:
                pairing = f"{home_name} vs {away_name}"
                status = "Selesai" if match_result(match) is not None else "Belum selesai"
                score_display = score.strip() or "-"

            rows.append(
                {
                    "Ronde": round_data["number"],
                    "Match": index,
                    "Pairing": pairing,
                    "Skor": score_display,
                    "Status": status,
                }
            )

    return pd.DataFrame(rows)


def completed_round(round_data: dict[str, Any]) -> bool:
    for match in round_data["matches"]:
        if match["home"] == "BYE" or match["away"] == "BYE":
            continue
        if match_result(match) is None:
            return False
    return True


def all_previous_rounds_completed(state: dict[str, Any]) -> bool:
    return all(completed_round(round_data) for round_data in state["rounds"])


def pair_next_round(state: dict[str, Any]) -> list[dict[str, Any]]:
    ranking = standings(state)
    played = played_pairs(state)
    available = [item.team_id for item in ranking]
    matches = []
    bye_match = None

    if len(available) % 2 == 1:
        bye_target = sorted(
            ranking,
            key=lambda item: (item.byes, item.wins, item.match_points, -item.seed),
        )[0]
        available.remove(bye_target.team_id)
        bye_match = {"home": bye_target.team_id, "away": "BYE", "score": "BYE"}

    while available:
        home = available.pop(0)
        opponent_index = 0

        if state["avoid_rematch"]:
            for index, candidate in enumerate(available):
                if tuple(sorted((home, candidate))) not in played:
                    opponent_index = index
                    break

        away = available.pop(opponent_index)
        matches.append({"home": home, "away": away, "score": ""})

    if bye_match is not None:
        matches.append(bye_match)

    return matches


def add_round(state: dict[str, Any]) -> None:
    round_number = len(state["rounds"]) + 1
    if round_number == 1:
        teams = sorted(state["teams"], key=lambda item: item["seed"])
        if len(teams) % 2 == 1:
            teams.append({"id": "BYE", "name": "BYE", "seed": 9999})
        matches = []
        for index in range(0, len(teams), 2):
            matches.append({"home": teams[index]["id"], "away": teams[index + 1]["id"], "score": ""})
    else:
        matches = pair_next_round(state)

    state["rounds"].append({"number": round_number, "matches": matches})
    save_state(state)


def reset_tournament() -> None:
    if DATA_FILE.exists():
        DATA_FILE.unlink()


def shuffle_team_names_input() -> None:
    names = []
    for line in st.session_state.get("team_names_text", "").splitlines():
        name = normalize_name(line)
        if name and name.lower() not in {item.lower() for item in names}:
            names.append(name)

    random.shuffle(names)
    st.session_state["team_names_text"] = "\n".join(names)


def render_css() -> None:
    st.markdown(
        """
        <style>
        .block-container {
            max-width: 1180px;
            padding-top: 1.2rem;
        }
        div[data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #e6e8ef;
            border-radius: 8px;
            padding: 12px 14px;
        }
        div[data-testid="stMetricLabel"] p {
            font-size: 0.86rem;
        }
        div[data-testid="stMetricValue"] {
            font-size: 1.45rem;
        }
        .match-box {
            border: 1px solid #e3e7ee;
            border-radius: 8px;
            padding: 12px;
            margin-bottom: 10px;
            background: #fbfcfe;
        }
        .team-line {
            display: flex;
            justify-content: space-between;
            gap: 12px;
            font-weight: 650;
            color: #172033;
        }
        .muted {
            color: #657086;
            font-size: 0.92rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar(state: dict[str, Any]) -> None:
    with st.sidebar:
        st.header("Pengaturan")
        state["name"] = st.text_input("Nama turnamen", value=state["name"])
        state["points_win"] = st.number_input("Poin jika menang", min_value=1, max_value=5, value=int(state["points_win"]))
        state["points_loss"] = st.number_input("Poin jika kalah", min_value=0, max_value=2, value=int(state["points_loss"]))
        state["avoid_rematch"] = st.toggle("Usahakan tidak rematch", value=bool(state["avoid_rematch"]))

        if st.button("Simpan pengaturan", use_container_width=True):
            save_state(state)
            st.success("Pengaturan disimpan.")

        st.divider()
        st.caption("Urutan klasemen")
        for item in DEFAULT_TIEBREAKERS:
            st.write(f"- {item}")

        st.divider()
        confirm_reset = st.checkbox("Saya yakin ingin reset data")
        if st.button("Reset turnamen", disabled=not confirm_reset, use_container_width=True):
            reset_tournament()
            st.rerun()


def render_team_setup(state: dict[str, Any]) -> None:
    st.subheader("Daftar Tim")
    st.caption("Masukkan satu tim per baris. Urutan baris dipakai sebagai seed ronde pertama.")

    existing_text = "\n".join(team["name"] for team in sorted(state["teams"], key=lambda item: item["seed"]))
    if "team_names_text" not in st.session_state:
        st.session_state["team_names_text"] = existing_text

    st.text_area(
        "Nama tim",
        height=180,
        placeholder="Contoh:\nRT 01\nRT 02\nKarang Taruna\nPemuda Utara",
        key="team_names_text",
    )

    col_save, col_shuffle = st.columns([1, 1])
    with col_save:
        if st.button("Simpan daftar tim", type="primary", use_container_width=True):
            names_text = st.session_state["team_names_text"]
            names = []
            for line in names_text.splitlines():
                name = normalize_name(line)
                if name and name.lower() not in {item.lower() for item in names}:
                    names.append(name)

            old_by_name = {team["name"].lower(): team for team in state["teams"]}
            state["teams"] = [
                old_by_name.get(name.lower(), make_team(name, index + 1)) | {"name": name, "seed": index + 1}
                for index, name in enumerate(names)
            ]
            state["rounds"] = []
            save_state(state)
            st.success("Daftar tim disimpan. Ronde lama dikosongkan agar pairing tetap rapi.")
            st.rerun()

    with col_shuffle:
        st.button("Acak seed", use_container_width=True, on_click=shuffle_team_names_input)


def render_round_controls(state: dict[str, Any]) -> None:
    st.subheader("Ronde dan Input Skor")

    if len(state["teams"]) < 2:
        st.info("Tambahkan minimal 2 tim dulu.")
        return

    if len(state["teams"]) % 2 == 1:
        st.info("Jumlah tim ganjil, jadi setiap ronde akan ada 1 tim yang mendapat BYE atau istirahat otomatis.")

    can_add = all_previous_rounds_completed(state)
    label = "Buat ronde 1" if not state["rounds"] else f"Buat ronde {len(state['rounds']) + 1}"
    if st.button(label, type="primary", disabled=not can_add):
        add_round(state)
        st.rerun()

    # if not can_add:
    #     st.warning("Selesaikan semua skor ronde berjalan sebelum membuat ronde berikutnya.")

    names = team_name_map(state)
    for round_index, round_data in enumerate(state["rounds"]):
        with st.expander(f"Ronde {round_data['number']}", expanded=round_index == len(state["rounds"]) - 1):
            for match_index, match in enumerate(round_data["matches"]):
                home_name = names.get(match["home"], "Tim dihapus")
                away_name = names.get(match["away"], "Tim dihapus")
                disabled = match["home"] == "BYE" or match["away"] == "BYE"
                if disabled:
                    bye_team = away_name if match["home"] == "BYE" else home_name
                    versus_text = "BYE"
                    helper_text = f"{bye_team} istirahat otomatis ronde ini. Tidak perlu input skor."
                else:
                    versus_text = "vs"
                    helper_text = "Format skor: 25-20, 22-25, 15-10"

                st.markdown(
                    f"""
                    <div class="match-box">
                        <div class="team-line"><span>{home_name}</span><span>{versus_text}</span><span>{away_name}</span></div>
                        <div class="muted">{helper_text}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                key = f"score_{round_index}_{match_index}"
                value = "BYE" if disabled else match.get("score", "")
                new_score = st.text_input("Skor set", value=value, key=key, disabled=disabled, label_visibility="collapsed")

                if not disabled and new_score != match.get("score", ""):
                    match["score"] = new_score
                    save_state(state)
                    st.rerun()

                if not disabled and new_score.strip() and match_result(match) is None:
                    st.error("Skor belum valid. Pastikan tiap set tidak seri dan pemenang set lebih banyak.")


def render_standings(state: dict[str, Any]) -> None:
    st.subheader("Klasemen")
    frame = standings_frame(state)
    if frame.empty:
        st.info("Klasemen akan muncul setelah tim ditambahkan.")
        return

    leader = frame.iloc[0]
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Jumlah tim", len(state["teams"]))
    col2.metric("Ronde", len(state["rounds"]))
    col3.metric("Pemimpin", leader["Tim"])
    col4.metric("Poin tertinggi", int(leader["Poin"]))

    st.dataframe(frame, hide_index=True, use_container_width=True)

    csv = frame.to_csv(index=False).encode("utf-8")
    st.download_button("Download klasemen CSV", csv, "klasemen_voli.csv", "text/csv")

    st.divider()
    st.subheader("Riwayat Pairing")
    history = pairing_history_frame(state)
    if history.empty:
        st.info("Riwayat pairing akan muncul setelah ronde dibuat.")
        return

    st.dataframe(history, hide_index=True, use_container_width=True)
    history_csv = history.to_csv(index=False).encode("utf-8")
    st.download_button("Download riwayat pairing CSV", history_csv, "riwayat_pairing_voli.csv", "text/csv")


def render_pairing_preview(state: dict[str, Any]) -> None:
    if not state["rounds"]:
        return

    names = team_name_map(state)
    current = state["rounds"][-1]
    st.subheader("Pairing Terakhir")
    for match in current["matches"]:
        home_name = names.get(match["home"], "Tim dihapus")
        away_name = names.get(match["away"], "Tim dihapus")
        if match["home"] == "BYE" or match["away"] == "BYE":
            bye_team = away_name if match["home"] == "BYE" else home_name
            st.write(f"{bye_team} mendapat BYE")
        else:
            st.write(f"{home_name} vs {away_name}")


def render_team_summary(state: dict[str, Any]) -> None:
    if not state["teams"]:
        return

    teams = sorted(state["teams"], key=lambda item: item["seed"])
    team_labels = [f"{team['seed']}. {team['name']}" for team in teams]
    st.markdown(f"**Daftar Tim:** {' | '.join(team_labels)}")


def main() -> None:
    st.set_page_config(page_title="Swiss System Voli Desa", page_icon="VB", layout="wide")
    render_css()

    state = load_state()
    render_sidebar(state)

    st.title(state["name"])
    st.caption("Atur turnamen dengan sistem Swiss.")

    if state["teams"]:
        render_team_summary(state)
        tab_rounds, tab_standings = st.tabs(["Pertandingan", "Klasemen"])

        with tab_rounds:
            left, right = st.columns([2, 1])
            with left:
                render_round_controls(state)
            with right:
                render_pairing_preview(state)

        with tab_standings:
            render_standings(state)
    else:
        tab_input = st.tabs(["Tim"])[0]

        with tab_input:
            render_team_setup(state)


if __name__ == "__main__":
    main()
