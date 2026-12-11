"""
Data: manhattan_coffee_shop_violations.csv, the Manhattan coffee and tea shops from the NYC
      Department of Health "DOHMH New York City Restaurant Inspection Results" (NYC Open Data)
URL: https://coffee-inspection-group5.streamlit.app/

Description:
This code creates an app for a Manhattan resident, student, or coffee enthusiast who wants
to compare coffee shops based on their health inspection results and identify their location.
A ZIP code filter in the sidebar controls the whole app. It answers three questions:
  1. Which shops in the selected area have a given latest inspection grade? (table and donut chart)
  2. How are violations split between critical and not critical? (bar chart)
  3. Where are the shops with serious violations? (PyDeck map with a minimum score slider)
Users can also save favorite shops to a CSV file, remove them, and download the list.

LLMs used: ChatGPT / Codex (OpenAI) and Claude (Anthropic), for generating and debugging code.
We reviewed, tested, and revised the AI code ourselves, as described in our skill comments
and Development Log.

References:
  - Streamlit documentation: https://docs.streamlit.io
  - Altair documentation: https://altair-viz.github.io
  - pydeck documentation: https://deckgl.readthedocs.io
  - NYC restaurant grading (score ranges for A, B, C): https://www.nyc.gov/site/doh/business/food-operators/letter-grading-for-restaurants.page
  - Photos in images/: https://www.pinterest.com/
"""

import datetime
from pathlib import Path
import streamlit as st
import pandas as pd
import altair as alt
import pydeck as pdk

# Folder that holds this app. Files the app reads and writes are found from
# here, so the app works no matter which folder it is started from.
APP_FOLDER = Path(__file__).parent


def load_data():
    df = pd.read_csv(APP_FOLDER / "manhattan_coffee_shop_violations.csv")

    # [STR_CLEAN] IDENTIFY & EXPLAIN 
    df.columns = [col.strip().lower() for col in df.columns]

    df["dba_clean"] = (
        df["dba"]
        .astype(str)
        .str.strip()
        .str.title()
    )

    df["grade_clean"] = (
        df["grade"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    df["score_clean"] = df["score"].apply(
        lambda x: 0 if pd.isna(x) else x
    )

    df["inspection_date"] = pd.to_datetime(
        df["inspection_date"],
        errors="coerce"
    )

    return df


# Rewritten version
# [AI_REWRITE] REVISE/REWRITE
# Changed it to keep one row per shop instead of all rows, preferring graded rows.
def get_latest_inspections(df):
    # Step 1: Sort so each shop's newest inspection is on top; when dates tie, graded rows come before blank rows.
    # False makes the date go descending order (newest to oldest); True makes the grade go ascending.
    # na_position="last" moves missing grades to the end, so a shop's blank row is never picked over its graded row.
    sorted_df = df.sort_values(
        ["inspection_date", "grade"],
        ascending=[False, True],
        na_position="last",
    )

    # Step 2: keep only the first row for each shop (the newest inspection, with a grade if it exists)
    one_per_shop = sorted_df.drop_duplicates(subset="camis")

    # Step 3: Return a table with one row per shop, unlike the AI version, which kept all rows from each shop's latest date.
    return one_per_shop

#[REUSE_FUNC] AUGMENT
def clean_zip(value):
    """Turn one ZIP code into a 5-character string, or None if it is missing.

    The inspection CSV stores ZIPs as floats (10001.0), the multiselect gives
    ints (10001), and saved_shops.csv gives strings ("10001"). Cleaning all of
    them the same way lets them be compared.
    """
    if pd.isna(value):
        return None
    try:
        return str(int(float(value))).zfill(5)
    except (TypeError, ValueError):
        return None

def filter_by_zip(shops, zipcodes=None, zip_column="zipcode"):
    """Keep only the rows whose ZIP code is in zipcodes.

    If no ZIP codes are chosen, every row is returned (all of Manhattan).
    zip_column lets the same function work on any table with a ZIP column.
    Rows with a missing ZIP never match a chosen ZIP.
    """
    if not zipcodes:
        return shops
    chosen = {clean_zip(z) for z in zipcodes}
    shop_zips = shops[zip_column].apply(clean_zip)
    return shops[shop_zips.isin(chosen)]

def describe_area(zipcodes=None):
    """Short text naming the area being shown, for captions and messages."""
    if not zipcodes:
        return "all of Manhattan"
    zip_text = ", ".join(clean_zip(z) for z in sorted(zipcodes))
    if len(zipcodes) == 1:
        return f"ZIP code {zip_text}"
    return f"ZIP codes {zip_text}"


# Photos live in the images/ folder next to this file.
IMAGE_FOLDER = APP_FOLDER / "images"


def show_image(file_name, alt, where=st):
    """Show one photo from images/ at full width. Skip it if the file is missing."""
    path = IMAGE_FOLDER / file_name
    if path.exists():
        where.image(str(path), width="stretch", alt=alt)


st.set_page_config(page_title="Manhattan Coffee Shop Inspections", page_icon="☕")

df = load_data()
latest_df = get_latest_inspections(df)

st.title("☕ Manhattan Coffee Shop Health Inspection Explorer")

show_image("manhattan_skyline.jpg", "Lower Manhattan skyline at sunset, seen from the water")

first_date = df["inspection_date"].min().strftime("%B %Y")
last_date = df["inspection_date"].max().strftime("%B %Y")

st.write(
    "Explore NYC health inspection results for Manhattan coffee and tea shops. "
    "Pick ZIP codes in the sidebar to focus on one area; every section below "
    "follows that choice. You can also save shops you want to keep an eye on."
)

with st.expander("How to read inspection results", icon=":material/info:"):
    st.markdown(
        f"""
- **Scores:** inspectors add points for each violation they find, so a **lower score is better**.
- **Grades:** an A means a score of 0–13, a B means 14–27, and a C means 28 or more.
  **N** means the shop has not been graded yet, and **Z** or **P** means a grade is pending.
- **Latest inspection:** each shop is shown with its most recent inspection. A shop may
  have fixed problems since then, or found new ones.
- **Coverage:** the data covers {df['camis'].nunique():,} coffee and tea shops in Manhattan,
  with inspections from {first_date} to {last_date}. It is a snapshot, not live data.
        """
    )

# ZIP code filter. It sits in the sidebar because it now controls every
# section of the app: the grade table, the saved shops list, the violation
# breakdown, and the map.
zip_options = [
    int(z)
    for z in sorted(
        latest_df["zipcode"]
        .dropna()
        .unique()
    )
]

show_image("coffee_trio.jpg", "Three cups holding ground coffee, a latte, and coffee beans", where=st.sidebar)

selected_zipcodes = st.sidebar.multiselect(
    "Filter by ZIP code",
    zip_options,
    key="zip_filter",
    placeholder="All of Manhattan",
)
st.sidebar.caption(
    f"Showing {describe_area(selected_zipcodes)}. "
    "Leave empty to see every ZIP code."
)

missing_zip_count = int(latest_df["zipcode"].isna().sum())
if selected_zipcodes and missing_zip_count > 0:
    shop_word = "shop has" if missing_zip_count == 1 else "shops have"
    st.sidebar.caption(
        f"{missing_zip_count} {shop_word} no ZIP code, "
        "so they only appear when no ZIP is selected."
    )


#Question 1
show_image("iced_coffee.jpg", "Iced latte and a small milk pitcher on a wooden tray")
st.header("Latest Inspection Grade (in Selected Area)")

grade_options = sorted(
    latest_df["grade_clean"]
    .dropna()
    .unique()
)

selected_grade = st.selectbox("Select Grade", grade_options)

filtered_df = latest_df[
    latest_df["grade_clean"] == selected_grade
]

filtered_df = filter_by_zip(filtered_df, selected_zipcodes)

shop_count = filtered_df["camis"].nunique()
st.caption(
    f"{shop_count} {'shop' if shop_count == 1 else 'shops'} with grade {selected_grade} "
    f"in {describe_area(selected_zipcodes)}."
)

# List_comp- Question 1
latest = latest_df.fillna({"building": ""})
zips = selected_zipcodes
grade = selected_grade

# [LIST_COMP] AUGMENT
# AI wrote this to build the table rows for the selected zip codes and grade.
# It loops through each shop in latest (one row per shop) and keeps only
# shops whose zip code is in zips AND whose latest grade matches grade,
# saving the name, address, grade, and inspection date for the table.
# Example: with zips = [10003] and grade = "A", the shops (shown here as
# name, zip, grade) ("Cafe One", 10003, "A") and ("Cafe Two", 10003, "B")
# become one row: [{"Name": "Cafe One", "Grade": "A", ...}]
# ("Cafe Two" is dropped because its grade is "B")

matches = [{"Name": shop.dba,
            "Address": f"{shop.building} {shop.street}",
            "Grade": shop.grade_clean,
            "Inspection date": shop.inspection_date.date()}
           for shop in latest.itertuples()
           if (not zips or shop.zipcode in zips) and shop.grade_clean == grade]

if matches:
    st.dataframe(matches, hide_index=True)
else:
    st.info(f"No shops with grade {grade} in {describe_area(zips)}.")

# Chart 2: donut chart of every shop's latest grade in the selected area.
# The grade picked above is highlighted; the other slices are faded.
GRADE_LABELS = {
    "A": "A",
    "B": "B",
    "C": "C",
    "N": "N (not yet graded)",
    "Z": "Z (grade pending)",
    "P": "P (pending, reopened)",
    "NAN": "No grade",
}
GRADE_COLORS = {
    "A": "#2E7D32",
    "B": "#F9A825",
    "C": "#C62828",
    "N": "#78909C",
    "Z": "#5C6BC0",
    "P": "#8D6E63",
    "NAN": "#BDBDBD",
}

area_shops = filter_by_zip(latest_df, selected_zipcodes)
grade_counts = area_shops["grade_clean"].value_counts().rename_axis("grade").reset_index(name="shops")

if not grade_counts.empty:
    grade_counts["label"] = grade_counts["grade"].map(GRADE_LABELS).fillna(grade_counts["grade"])
    grade_counts["share"] = grade_counts["shops"] / grade_counts["shops"].sum()
    grade_counts = grade_counts.sort_values("grade")

    grade_chart = (
        alt.Chart(
            grade_counts,
            title=alt.Title(
                f"Latest grade of every shop in {describe_area(selected_zipcodes)}",
                subtitle=f"Grade {selected_grade} is highlighted",
            ),
        )
        .mark_arc(innerRadius=70, stroke="white", strokeWidth=2)
        .encode(
            theta=alt.Theta("shops:Q"),
            order=alt.Order("grade:N"),
            color=alt.Color(
                "label:N",
                title="Latest grade",
                sort=grade_counts["label"].tolist(),
                scale=alt.Scale(
                    domain=grade_counts["label"].tolist(),
                    range=[GRADE_COLORS.get(g, "#BDBDBD") for g in grade_counts["grade"]],
                ),
            ),
            opacity=alt.condition(
                alt.datum.grade == selected_grade, alt.value(1.0), alt.value(0.35)
            ),
            tooltip=[
                alt.Tooltip("label:N", title="Grade"),
                alt.Tooltip("shops:Q", title="Shops"),
                alt.Tooltip("share:Q", title="Share of shops", format=".0%"),
            ],
        )
        .properties(height=320)
    )
    st.altair_chart(
        grade_chart,
        alt=f"Share of shops by latest grade in {describe_area(selected_zipcodes)}",
    )

#[FILE_IO] REVISE / REWRITE:
SAVED_FILE = APP_FOLDER / "saved_shops.csv"
SAVED_COLUMNS = ["camis", "dba_clean", "address", "zipcode", "saved_on"]

def load_saved_shops(path=SAVED_FILE):
    """Read the saved shops CSV and return it as a DataFrame.

    A missing or empty file means nothing is saved yet, so an empty table is
    returned. Every column is read as text so CAMIS IDs and ZIP codes keep
    their exact form.
    """
    try:
        saved = pd.read_csv(path, dtype=str)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return pd.DataFrame(columns=SAVED_COLUMNS)
    except pd.errors.ParserError:
        st.warning(
            "saved_shops.csv could not be read, so the saved list starts "
            "empty. Saving a shop will replace the file."
        )
        return pd.DataFrame(columns=SAVED_COLUMNS)

    # A file saved by an older version of the app may lack a column.
    for column in SAVED_COLUMNS:
        if column not in saved.columns:
            saved[column] = ""

    saved["zipcode"] = saved["zipcode"].apply(clean_zip)
    saved = saved.fillna("")
    return saved[SAVED_COLUMNS].drop_duplicates(subset="camis")

def write_saved_shops(saved, path=SAVED_FILE):
    """Write the saved shops table back to the CSV file."""
    saved[SAVED_COLUMNS].to_csv(path, index=False)

show_image("cafe_doors.jpg", "Wooden cafe doors with customers seated inside")
st.subheader("Saved shops")

saved_df = load_saved_shops()

if filtered_df.empty:
    st.info("No shops match the current filters. Change the filters to save a shop.")
else:
    shop_options = filtered_df.drop_duplicates(subset="camis").copy()
    shop_options["camis"] = shop_options["camis"].astype(str)
    shop_options["zipcode"] = shop_options["zipcode"].apply(clean_zip)
    shop_options["address"] = (
        shop_options["building"].fillna("").astype(str).str.strip()
        + " "
        + shop_options["street"].fillna("").astype(str).str.strip()
    ).str.strip()

    shop_labels = {
        row["camis"]: f"{row['dba_clean']} | {row['address']} | ZIP {row['zipcode']}"
        for _, row in shop_options.iterrows()
    }

    selected_camis = st.selectbox(
        "Choose a shop to save",
        shop_options["camis"].tolist(),
        format_func=lambda camis: shop_labels[camis]
    )

    if st.button("Save shop", icon=":material/bookmark_add:"):
        if selected_camis in saved_df["camis"].values:
            st.info("This shop is already saved.")
        else:
            new_shop = shop_options.loc[
                shop_options["camis"] == selected_camis,
                ["camis", "dba_clean", "address", "zipcode"]
            ].copy()
            new_shop["saved_on"] = datetime.date.today().isoformat()
            saved_df = pd.concat([saved_df, new_shop], ignore_index=True)
            write_saved_shops(saved_df)
            st.success(f"Saved {shop_labels[selected_camis]}.")

if saved_df.empty:
    st.write("No saved shops yet.")
else:
    # Join the saved list to the latest inspections, so each saved shop shows
    # its current grade and score instead of only the name and address.
    latest_info = latest_df.drop_duplicates(subset="camis")[
        ["camis", "grade_clean", "score_clean", "inspection_date"]
    ].copy()
    latest_info["camis"] = latest_info["camis"].astype(str)
    saved_view = saved_df.merge(latest_info, on="camis", how="left")

    only_selected_area = st.checkbox(
        f"Only show saved shops in {describe_area(selected_zipcodes)}",
        disabled=not selected_zipcodes,
    )
    if only_selected_area:
        saved_view = filter_by_zip(saved_view, selected_zipcodes)

    if saved_view.empty:
        st.info(f"None of your saved shops are in {describe_area(selected_zipcodes)}.")
    else:
        st.dataframe(
            saved_view,
            hide_index=True,
            column_config={
                "camis": "CAMIS",
                "dba_clean": "Shop",
                "address": "Address",
                "zipcode": "ZIP",
                "saved_on": "Saved on",
                "grade_clean": "Latest grade",
                "score_clean": "Latest score",
                "inspection_date": st.column_config.DateColumn("Last inspected"),
            },
        )

    saved_labels = {
        row["camis"]: f"{row['dba_clean']} | {row['address']}"
        for _, row in saved_df.iterrows()
    }
    remove_camis = st.selectbox(
        "Choose a saved shop to remove",
        saved_df["camis"].tolist(),
        format_func=lambda camis: saved_labels[camis],
    )

    if st.button("Remove shop", icon=":material/bookmark_remove:"):
        saved_df = saved_df[saved_df["camis"] != remove_camis]
        write_saved_shops(saved_df)
        st.rerun()

    st.download_button(
        "Download saved shops (CSV)",
        data=saved_df[SAVED_COLUMNS].to_csv(index=False),
        file_name="saved_shops.csv",
        mime="text/csv",
        icon=":material/download:",
    )


#Question 2
#[LOOP_VS_PANDAS] AUGMENT

# AI originally answered this question using Pandas value_counts(). I augmented  by adding a second approach that uses a loop and a dictionary to answer the same question.
#
# To demonstrate this skill:
#
# 1. A loop goes through every value in the critical_flag column and stores the counts in a dictionary.
#
# 2. Pandas uses value_counts() to count the same values.
#
# The app then compares both answers to make sure they match.
#
# Example:
#
# ["Critical", "Critical", "Not Critical"]
#
# becomes
#
# {"Critical": 2, "Not Critical": 1}
#
# If both methods produce the same counts, the app confirms the results match.

show_image("pour_over_kettle.jpg", "Pour-over kettle and coffee grinder on a cafe counter")
st.header("Violation Type Breakdown")

violation_choice = st.selectbox(
    "Violation Type",
    ["All", "Critical", "Not Critical"]
)

if violation_choice == "All":
    question2_df = df

else:
    question2_df = df[
        df["critical_flag"] == violation_choice
    ]

question2_df = filter_by_zip(question2_df, selected_zipcodes)
st.caption(
    f"{violation_choice} violations from every inspection on record in "
    f"{describe_area(selected_zipcodes)}. These are counts of violations, not shops: "
    "one inspection can cite several violations, and shops inspected more often "
    "add more to the total. Critical violations are the ones most likely to make "
    "people sick; Not Applicable rows are inspections where no violation applied."
)

if question2_df.empty:
    st.info(f"No {violation_choice.lower()} violations in {describe_area(selected_zipcodes)}.")

# Pandas solution

violation_counts = (
    question2_df["critical_flag"]
    .value_counts()
)

# Chart 1: bar chart of violations by type, one fixed color per type.
TYPE_COLORS = {
    "Critical": "#C62828",
    "Not Critical": "#F9A825",
    "Not Applicable": "#90A4AE",
}

counts_df = violation_counts.rename_axis("violation_type").reset_index(name="violations")

if not counts_df.empty:
    violation_chart = (
        alt.Chart(
            counts_df,
            title=alt.Title(
                f"Violations by type in {describe_area(selected_zipcodes)}",
                subtitle="Count of every violation cited in coffee shop inspections",
            ),
        )
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("violation_type:N", title="Violation type", sort="-y",
                    axis=alt.Axis(labelAngle=0)),
            y=alt.Y("violations:Q", title="Number of violations"),
            color=alt.Color(
                "violation_type:N",
                scale=alt.Scale(domain=list(TYPE_COLORS), range=list(TYPE_COLORS.values())),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("violation_type:N", title="Violation type"),
                alt.Tooltip("violations:Q", title="Violations", format=","),
            ],
        )
        .properties(height=320)
    )
    st.altair_chart(
        violation_chart,
        alt=f"Number of violations by type in {describe_area(selected_zipcodes)}",
    )

st.dataframe(
    violation_counts.reset_index()
)

# Loop + Dictionary solution

loop_counts = {}

for flag in question2_df["critical_flag"]:

    if flag in loop_counts:

        loop_counts[flag] += 1

    else:

        loop_counts[flag] = 1

pandas_counts = (
    question2_df["critical_flag"]
    .value_counts()
    .to_dict()
)

if loop_counts == pandas_counts:

    # The two methods agree, so nothing needs to be shown to the user.
    pass

else:

    st.warning(
 "Loop and Pandas results do not match.")

#Question 3
show_image("outdoor_seating.jpg", "Outdoor cafe seating with wooden stools on gravel")
st.header("Location of Shops With Serious Violations")

st.write(
    "Use the slider to show only shops whose latest inspection score is at or above "
    "a level. The default, 28, is where a C grade starts."
)

max_score = int(latest_df["score_clean"].max())
score_limit = st.slider("Minimum Inspection Score", 0, max_score, 28)

map_df = latest_df[
    latest_df["score_clean"] >= score_limit
]

map_df = filter_by_zip(map_df, selected_zipcodes)

if map_df.empty:
    st.info(
        f"No shops in {describe_area(selected_zipcodes)} have a score of "
        f"{score_limit} or higher. Lower the score or pick other ZIP codes."
    )

# PyDeck map: one dot per shop, colored by score range and sized by score,
# with a tooltip that shows the shop's details on hover.
map_points = map_df.dropna(subset=["latitude", "longitude"])
# Some rows have 0, 0 as a location, which would put dots in the ocean.
map_points = map_points[(map_points["latitude"] != 0) & (map_points["longitude"] != 0)].copy()


def score_color(score):
    """Color for one inspection score, using NYC's grade cutoffs (lower is better)."""
    if score >= 28:
        return [198, 40, 40, 210]    # 28 or more: C range (red)
    if score >= 14:
        return [249, 168, 37, 210]   # 14 to 27: B range (amber)
    return [46, 125, 50, 210]        # 0 to 13: A range (green)


if not map_points.empty:
    map_points["address"] = (
        map_points["building"].fillna("").astype(str).str.strip()
        + " "
        + map_points["street"].fillna("").astype(str).str.strip()
    ).str.strip()
    map_points["score"] = map_points["score_clean"].astype(int)
    map_points["inspected"] = map_points["inspection_date"].dt.strftime("%Y-%m-%d").fillna("")
    map_points["color"] = map_points["score"].apply(score_color)
    map_points["radius"] = 30 + map_points["score"] * 2

    shop_layer = pdk.Layer(
        "ScatterplotLayer",
        data=map_points[["dba_clean", "address", "grade_clean", "score", "inspected",
                         "latitude", "longitude", "color", "radius"]],
        get_position=["longitude", "latitude"],
        get_fill_color="color",
        get_radius="radius",
        radius_min_pixels=4,
        radius_max_pixels=20,
        stroked=True,
        get_line_color=[255, 255, 255],
        line_width_min_pixels=1,
        pickable=True,
    )

    # Zoom in on the chosen ZIP codes, or show all of Manhattan.
    if selected_zipcodes:
        view = pdk.ViewState(
            latitude=map_points["latitude"].mean(),
            longitude=map_points["longitude"].mean(),
            zoom=13,
        )
    else:
        view = pdk.ViewState(latitude=40.765, longitude=-73.975, zoom=11.2)

    shop_map = pdk.Deck(
        layers=[shop_layer],
        initial_view_state=view,
        map_style=pdk.map_styles.CARTO_LIGHT,
        tooltip={
            "html": "<b>{dba_clean}</b><br/>{address}<br/>"
                    "Grade: {grade_clean} &middot; Score: {score}<br/>"
                    "Inspected: {inspected}",
        },
    )
    st.pydeck_chart(
        shop_map,
        alt=f"Map of shops in {describe_area(selected_zipcodes)} "
            f"with an inspection score of {score_limit} or higher",
    )
    st.caption(
        ":green[●] Score 0–13 (A range) · :orange[●] 14–27 (B range) · "
        ":red[●] 28 or more (C range). Bigger dots mean higher (worse) scores. "
        "Hover over a dot to see the shop. Shops with no recorded location are not shown, "
        "and a shop with no score yet counts as 0."
    )

critical_count = 0
for flag in df["critical_flag"]:
    if flag == "Critical":
        critical_count += 1

st.write(f"Critical Violations: {critical_count}")

#[DEPLOY] AUGMENT
# The project files were added to a GitHUb repository then the app was hosted on a Streamlit Community Cloud.
# The GitHub repository link is: https://github.com/jorgegarciagzzz/Coffee-inspection and
# the website URL is: https://coffee-inspection-group5.streamlit.app/
