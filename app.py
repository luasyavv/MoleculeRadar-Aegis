import streamlit as st
import pandas as pd

from processing.pipeline import (
    run_intelligent_pipeline,
    load_latest_ranking
)
from analytics.economic_page import render_economic_page
from processing.unified import unify_candidates
from processing.enrichment import enrich_molecule, save_enrichment
from collectors.discovery import run_discovery
from datetime import date, timedelta

from collectors.asian import load_asian_trials

from collectors.clinicaltrials import collect_snapshot

import json
from pathlib import Path

from processing.source_adapter import (
    normalize_external_records
)

from processing.dossier_view import render_dossier

from processing.radar_snapshot import (
    save_radar_snapshot,
    list_radar_snapshots
)

from processing.candidates import (
    extract_candidates,
    aggregate_candidates
)
from collectors.international import (
    run_international_monitoring
)

from analytics.economics import calculate_market
import plotly.express as px

from processing.dossier import (
    build_dossier,
    save_dossier,
    load_dossiers
)
from processing.source_adapter import (
    normalize_external_records
)

from llm.deepseek import analyze_dossier

from analytics.pharmacoeconomics import (
    calculate_pharmacoeconomics
)
from processing.cohort_pipeline import (
    run_cohort_pipeline
)
from analytics.budget_impact import (
    calculate_budget_impact
)


from analytics.scenarios import (
    calculate_scenarios
)

from analytics.economic_storage import (
    save_economic_model,
    load_economic_model
)
from analytics.cohorts import (
    load_epidemiology,
    calculate_cohort,
    cagr
)
from processing.snapshot_diff import (
    read_snapshot,
    compare_snapshots
)

from processing.radar_snapshot import (
    save_radar_snapshot,
    list_radar_snapshots
)
COUNTRY_MAP = {
    "США": "United States",
    "Китай": "China",
    "Япония": "Japan"
}


INDICATION_MAP = {

    "Все направления": [],

    "Кардиология": [
        "cardiovascular diseases",
        "hypertension",
        "heart failure",
        "atherosclerosis",
        "coronary artery disease",
        "atrial fibrillation",
        "cardiomyopathy",
        "pulmonary arterial hypertension",
        "thromboembolism",
        "dyslipidemia"
    ],

    "Онкология": [
        "cancer",
        "neoplasms",
        "solid tumor",
        "leukemia",
        "lymphoma",
        "multiple myeloma"
    ],

    "Эндокринология и метаболизм": [
        "diabetes mellitus",
        "obesity",
        "metabolic diseases",
        "endocrine diseases",
        "thyroid diseases"
    ],

    "Иммунология и ревматология": [
        "autoimmune diseases",
        "rheumatoid arthritis",
        "systemic lupus erythematosus",
        "inflammatory diseases"
    ],

    "Неврология": [
        "neurological disorders",
        "Alzheimer disease",
        "Parkinson disease",
        "multiple sclerosis",
        "epilepsy"
    ],

    "Инфекционные заболевания": [
        "infectious diseases",
        "viral infections",
        "bacterial infections"
    ],

    "Гематология": [
        "hematologic diseases",
        "anemia",
        "hemophilia",
        "sickle cell disease"
    ],

    "Гастроэнтерология": [
        "gastrointestinal diseases",
        "inflammatory bowel disease",
        "Crohn disease",
        "ulcerative colitis",
        "liver diseases"
    ],

    "Нефрология": [
        "kidney diseases",
        "chronic kidney disease"
    ],

    "Пульмонология": [
        "respiratory diseases",
        "asthma",
        "COPD",
        "pulmonary fibrosis"
    ],

    "Дерматология": [
        "skin diseases",
        "psoriasis",
        "atopic dermatitis"
    ],

    "Офтальмология": [
        "eye diseases",
        "macular degeneration",
        "glaucoma"
    ],

    "Редкие заболевания": [
        "rare diseases",
        "orphan diseases"
    ]
}


PHASE_MAP = {
    "Ранняя I": ["EARLY_PHASE1"],
    "I": ["PHASE1"],
    "I/II": ["PHASE1", "PHASE2"],
    "II": ["PHASE2"],
    "II/III": ["PHASE2", "PHASE3"],
    "III": ["PHASE3"],
    "IV": ["PHASE4"],
    "Без обозначенной фазы": ["NA"]
}

# Настройки страницы
st.set_page_config(
    page_title="MoleculeRadar",
    layout="wide"
)

@st.cache_data
def load_snapshot(filepath, modified_at):

    with open(filepath, "r", encoding="utf-8") as file:
        snapshot = json.load(file)

    return snapshot

# Заголовок приложения
st.title("MoleculeRadar")
st.caption("Pharmaceutical Intelligence Platform")

# Боковое меню
st.sidebar.title("Навигация")

page = st.sidebar.radio(
    "Раздел системы",
    [
        "Главная",
        "Радар молекул",
        "Интеллектуальный отбор",
        "Досье кандидатов",
        "Динамика разработок",
        "Эпидемиология и когорты",
        "Экономическая модель",
        "Источники и аудит"
    ]
)

# Главная страница

if page == "Главная":

    st.header("Мониторинг лекарственных разработок")

    st.write(
        "Поиск и оценка перспективных лекарственных "
        "продуктов всех терапевтических направлений и модальностей."
    )

    st.caption(
        "Автоматический источник: ClinicalTrials.gov. "
        "География определяется по месту проведения "
        "клинических исследований."
    )

    st.subheader("Параметры поиска")

    with st.form("monitoring_form"):

        col1, col2 = st.columns(2)

        with col1:

            countries = st.multiselect(
                "Страны",
                list(COUNTRY_MAP),
                default=list(COUNTRY_MAP)
            )

            indications = st.multiselect(
                "Терапевтические направления",
                list(INDICATION_MAP),
                default=["Кардиология"]
            )

        with col2:

            phases = st.multiselect(
                "Фазы клинических исследований",
                list(PHASE_MAP),
                default=["I", "I/II", "II"]
            )

            period = st.date_input(
                "Период обновления записей",
                value=(
                    date.today() - timedelta(days=30),
                    date.today()
                ),
                max_value=date.today()
            )

        submitted = st.form_submit_button(
            "Запустить мониторинг",
            type="primary"
        )

    if submitted:

        if not countries:
            st.error("Выберите хотя бы одну страну.")

        elif not indications:
            st.error("Выберите терапевтическое направление.")

        elif not phases:
            st.error("Выберите клиническую фазу.")

        elif len(period) != 2:
            st.error("Укажите начало и конец периода.")

        else:

            selected_countries = [
                COUNTRY_MAP[country]
                for country in countries
            ]

            if "Все направления" in indications:

                selected_indications = [""]

            else:

                selected_indications = sorted({
                    term
                    for indication in indications
                    for term in INDICATION_MAP[indication]
                })

            selected_phases = sorted({
                phase
                for label in phases
                for phase in PHASE_MAP[label]
            })

            start_date = period[0].isoformat()
            end_date = period[1].isoformat()

            try:

                with st.spinner(
                    "Получение данных ClinicalTrials.gov..."
                ):

                    snapshot = collect_snapshot(
                        indications=selected_indications,
                        countries=selected_countries,
                        phases=selected_phases,
                        start_date=start_date,
                        end_date=end_date
                    )

                    selected_phase_sets = [
                        set(PHASE_MAP[label])
                        for label in phases
                    ]

                    filtered_studies = []

                    for study in snapshot["studies"]:

                        protocol = study.get(
                            "protocolSection", {}
                        )

                        study_phases = set(
                            protocol.get(
                                "designModule", {}
                            ).get("phases", []) or ["NA"]
                        )

                        if study_phases in selected_phase_sets:
                            filtered_studies.append(study)

                    interventions = extract_candidates(
                        filtered_studies
                    )

                    candidates = aggregate_candidates(
                        interventions
                    )

                    st.session_state["monitoring_result"] = {
                        "snapshot": snapshot,
                        "candidates": candidates,
                        "interventions": interventions,
                        "matched_studies": len(filtered_studies)
                    }

            except Exception as error:

                st.error(f"Ошибка мониторинга: {error}")

    if "monitoring_result" in st.session_state:

        result = st.session_state["monitoring_result"]

        snapshot = result["snapshot"]
        candidates = result["candidates"]

        if snapshot.get("complete"):

            st.success(
                "Мониторинг завершён. "
                "Исходный срез сохранён."
            )

        else:

            st.warning(
                "Мониторинг завершён с ошибками. "
                "Выгрузка может быть неполной."
            )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Исследования API",
            snapshot["study_count"]
        )

        col2.metric(
            "Соответствуют фазам",
            result["matched_studies"]
        )

        col3.metric(
            "Предварительные кандидаты",
            len(candidates)
        )

        col4.metric(
            "Ошибки запросов",
            len(snapshot.get("errors", []))
        )

        st.caption(
            "Дата получения: "
            + snapshot["retrieved_at"]
        )

        if snapshot.get("errors"):

            with st.expander("Ошибки источника"):
                st.json(snapshot["errors"])

        st.subheader("Обнаруженные кандидаты")

        if candidates.empty:

            st.info(
                "По выбранным параметрам "
                "кандидаты не найдены."
            )

        else:

            st.dataframe(
                candidates,
                hide_index=True,
                use_container_width=True
            )

            st.caption(
                "Модальность, новизна и клиническая "
                "перспективность требуют проверки."
            )

            st.download_button(
                "Скачать результаты мониторинга",
                candidates.to_csv(index=False).encode(
                    "utf-8-sig"
                ),
                file_name="monitoring_candidates.csv",
                mime="text/csv"
            )

# Остальные страницы


elif page == "Эпидемиология и когорты":

    st.subheader(
        "Автоматический анализ целевой когорты"
    )

    disease_map = {

        "Артериальная гипертензия":
            "Hypertension",

        "Хроническая сердечная недостаточность":
            "Heart Failure",

        "Дислипидемия":
            "Dyslipidemia",

        "Фибрилляция предсердий":
            "Atrial Fibrillation",

        "Ишемическая болезнь сердца":
            "Coronary Artery Disease",

        "Легочная артериальная гипертензия":
            "Pulmonary Arterial Hypertension",

        "Рак предстательной железы":
            "Prostate Cancer",

        "Другое заболевание":
            ""
    }

    with st.form("automatic_cohort_analysis"):

        selected_disease = st.selectbox(

            "Нозология",

            list(disease_map)
        )

        custom_disease = st.text_input(

            "Другое заболевание "
            "(название на английском)",

            placeholder="Optional"
        )

        molecule = st.text_input(

            "Лекарственный продукт",

            placeholder="Baxdrostat"
        )

        search_depth = st.selectbox(

            "Глубина поиска",

            [3, 6, 10],

            index=0
        )

        refresh = st.checkbox(

            "Принудительно обновить данные",

            value=False
        )

        run_cohort = st.form_submit_button(

            "Найти данные и проанализировать когорту",

            type="primary"
        )

    if run_cohort:

        disease = (

            custom_disease.strip()

            or disease_map[selected_disease]
        )

        if not disease:

            st.warning(
                "Укажите заболевание."
            )

        else:

            try:

                with st.spinner(

                    "Поиск публикаций и "
                    "анализ доказательной базы..."

                ):

                    report = run_cohort_pipeline(

                        disease=disease,

                        molecule=molecule.strip(),

                        force_refresh=refresh,

                        limit_per_query=search_depth
                    )

                    st.session_state[
                        "automatic_cohort_report"
                    ] = report

            except Exception as error:

                st.error(
                    f"Ошибка анализа: {error}"
                )

    report = st.session_state.get(
        "automatic_cohort_report"
    )

    if report:

        analysis = report["analysis"]

        st.caption(

            report["disease"]

            + " | "

            + report["molecule"]

            + " | "

            + report["created_at"]
        )

        if report.get("from_cache"):

            st.caption(
                "Загружен сохраненный анализ."
            )

        a, b = st.columns(2)

        a.metric(

            "Найдено публикаций",

            len(report["sources"])
        )

        b.metric(

            "Эпидемиологических параметров",

            len([

                row

                for row in analysis["epidemiology"]

                if row["value"] is not None
            ])
        )

        tabs = st.tabs([

            "Целевая когорта",

            "Медицинская потребность",

            "Эпидемиология",

            "Рынок и конкуренты",

            "Безопасность",

            "Источники"
        ])

        with tabs[0]:

            st.markdown(
                "### Целевая популяция"
            )

            st.write(
                analysis["target_cohort"]
            )

            st.markdown(
                "**Критерии включения**"
            )

            for item in analysis[
                "inclusion_criteria"
            ]:

                st.write("•", item)

            st.markdown(
                "**Ограничения**"
            )

            for item in analysis[
                "exclusion_criteria"
            ]:

                st.write("•", item)

            st.markdown(
                "**Соответствие механизму действия**"
            )

            st.write(
                analysis["mechanism_match"]
            )

        with tabs[1]:

            st.write(
                analysis["disease_overview"]
            )

            st.write(
                analysis["unmet_need"]
            )

            st.markdown(
                "**Потенциальные преимущества**"
            )

            for item in analysis[
                "clinical_advantages"
            ]:

                st.write("•", item)

        with tabs[2]:

            st.dataframe(

                analysis["epidemiology"],

                hide_index=True
            )

        with tabs[3]:

            st.write(
                analysis["market_assessment"]
            )

            st.markdown(
                "**Конкуренты**"
            )

            for item in analysis[
                "competitors"
            ]:

                st.write("•", item)

            st.markdown(
                "**Экономические параметры**"
            )

            st.dataframe(

                analysis[
                    "economic_parameters"
                ],

                hide_index=True
            )

        with tabs[4]:

            for item in analysis[
                "clinical_risks"
            ]:

                st.write("•", item)

        with tabs[5]:

            st.dataframe(

                [

                    {

                        "ID":
                            source["source_id"],

                        "Название":
                            source["title"],

                        "Год":
                            source["year"],

                        "URL":
                            source["source_url"]
                    }

                    for source in report["sources"]
                ],

                hide_index=True,

                column_config={

                    "URL":
                        st.column_config.LinkColumn()
                }
            )

            with st.expander(
                "Аудит поисковых запросов"
            ):

                st.dataframe(
                    report["audit"],
                    hide_index=True
                )

        st.subheader("Пробелы доказательной базы")

        for item in analysis["missing_data"]:

            st.write("•", item)

        st.download_button(

            "Скачать автоматический анализ JSON",

            json.dumps(

                report,

                ensure_ascii=False,

                indent=2

            ).encode("utf-8"),

            file_name="cohort_analysis.json",

            mime="application/json"
        )

    st.divider()

    st.subheader(
        "Локальная эпидемиологическая база"
    )

    st.header("Эпидемиология и целевые когорты")

    st.caption(
        "Оценка медицинской потребности "
        "и потенциальной численности пациентов"
    )

    epidemiology = load_epidemiology()

    col1, col2 = st.columns(2)

    with col1:

        country = st.selectbox(
            "Страна",
            sorted(epidemiology["country"].unique()),
            index=int(
                sorted(
                    epidemiology["country"].unique()
                ).index("Россия")
            )
        )

    country_data = epidemiology[
        epidemiology["country"] == country
    ]

    with col2:

        disease = st.selectbox(
            "Заболевание",
            sorted(country_data["disease"].unique())
        )

    selected = country_data[
        country_data["disease"] == disease
    ].copy()

    st.subheader("Эпидемиологические показатели")

    for start in range(0, len(selected), 3):

        columns = st.columns(3)

        records = selected.iloc[
            start:start + 3
        ].to_dict("records")

        for col, row in zip(columns, records):

            if row["unit"] == "%":

                display = f"{row['value']:.1f}%"

            else:

                display = (
                    f"{row['value']:,.0f} "
                    + row["unit"]
                )

            with col:

                st.metric(
                    row["metric"],
                    display
                )

                st.caption(
                    str(row["period"])
                )

    with st.expander(
        "Источники и методологические ограничения"
    ):

        st.dataframe(
            selected,
            hide_index=True,
            column_config={
                "source_url":
                    st.column_config.LinkColumn(
                        "Источник"
                    )
            }
        )

    st.warning(
        "Данные импортированы из материалов команды. "
        "Необходима проверка первоисточников. "
        "Показатели разных стран, периодов и выборок "
        "не всегда сопоставимы."
    )

    st.divider()

    st.subheader("Динамика заболевания")

    historical = selected.copy()

    historical["year"] = pd.to_numeric(
        historical["period"],
        errors="coerce"
    )

    historical = historical.dropna(
        subset=["year"]
    )

    available_metrics = [

        metric

        for metric, group
        in historical.groupby("metric")

        if group["year"].nunique() >= 2
    ]

    if available_metrics:

        metric = st.selectbox(
            "Показатель динамики",
            available_metrics
        )

        history = historical[
            historical["metric"] == metric
        ].sort_values("year")

        st.plotly_chart(
            px.line(
                history,
                x="year",
                y="value",
                markers=True,
                title=metric
            ),
            use_container_width=True
        )

        st.caption(
            "CAGR допустим только для "
            "методологически сопоставимых наблюдений."
        )

        comparable = st.checkbox(
            "Подтверждена сопоставимость наблюдений"
        )

        if comparable:

            first = history.iloc[0]

            last = history.iloc[-1]

            growth = cagr(
                first["value"],
                last["value"],
                last["year"] - first["year"]
            )

            if growth is not None:

                st.metric(
                    "Среднегодовой темп изменения",
                    f"{growth:.2%}"
                )

    else:

        st.info(
            "Недостаточно исторических наблюдений "
            "для расчета динамики."
        )

    st.divider()

    st.subheader("Конструктор целевой когорты")

    st.caption(
        "Каждая доля применяется к предыдущей "
        "группе пациентов, а не ко всей популяции."
    )

    population_records = selected[
        selected["metric"] == "Число пациентов"
    ]

    default_population = 0

    if not population_records.empty:

        default_population = int(
            population_records.iloc[0]["value"]
        )

    with st.form("cohort_calculator"):

        population = st.number_input(
            "Исходная популяция, человек",
            min_value=0,
            value=default_population
        )

        stages_count = st.selectbox(
            "Количество критериев отбора",
            [1, 2, 3, 4, 5],
            index=4
        )

        stages = []

        stage_sources = []

        labels = [
            "Диагностированы",
            "Соответствуют клиническому профилю",
            "Соответствуют показаниям препарата",
            "Нет противопоказаний",
            "Имеют доступ к терапии"
        ]

        # Все поля выводятся внутри формы,
        # используются только выбранные критерии.

        for i, default_label in enumerate(labels):

            st.markdown(
                f"**Критерий {i + 1}**"
            )

            name = st.text_input(
                "Название критерия",
                value=default_label,
                key=f"cohort_name_{i}"
            )

            known = st.checkbox(
                "Доля известна",
                value=False,
                key=f"cohort_known_{i}"
            )

            fraction = st.number_input(
                "Доля от предыдущей группы, %",
                min_value=0.0,
                max_value=100.0,
                value=0.0,
                key=f"cohort_fraction_{i}"
            )

            source = st.text_input(
                "Источник или сценарное допущение",
                key=f"cohort_source_{i}"
            )

            stages.append(
                (
                    name,
                    fraction / 100 if known else None
                )
            )

            stage_sources.append(source)

        submitted = st.form_submit_button(
            "Рассчитать целевую когорту"
        )

    if submitted:

        funnel = calculate_cohort(
            population,
            stages[:stages_count]
        )

        funnel["source"] = (
            ["Исходная популяция"]
            + stage_sources[:stages_count]
        )

        st.session_state["cohort_result"] = {
            "country": country,
            "disease": disease,
            "population": population,
            "funnel": funnel,
            "sources": stage_sources[:stages_count]
        }

    result = st.session_state.get(
        "cohort_result"
    )

    if result:

        st.caption(
            f"Последний расчет: "
            f"{result['country']} | "
            f"{result['disease']}"
        )

        funnel = result["funnel"]

        plot_data = funnel.dropna(
            subset=["patients"]
        )

        if not plot_data.empty:

            fig = px.funnel(
                plot_data,
                x="patients",
                y="stage",
                title="Воронка целевой популяции"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        st.dataframe(
            funnel,
            hide_index=True
        )

        final_population = funnel.iloc[-1][
            "patients"
        ]

        if pd.notna(final_population):

            st.metric(
                "Расчетная доступная когорта",
                f"{final_population:,.0f}"
            )

            if st.button(
                "Передать когорту в экономическую модель",
                disabled=result["country"] != "Россия"
            ):

                st.session_state[
                    "economic_cohort"
                ] = {
                    "population": float(final_population),
                    "country": result["country"],
                    "disease": result["disease"],
                    "sources": result["sources"]
                }

                st.success(
                    "Когорта передана. "
                    "Откройте экономическую модель."
                )

        else:

            st.warning(
                "Целевая популяция неизвестна: "
                "необходимо заполнить недостающие доли."
            )

elif page == "Радар молекул":

    st.subheader(
        "Международные регуляторные источники"
    )

    with st.form("international_monitoring"):

        sources = st.multiselect(
            "Источники мониторинга",
            [
                "Drugs@FDA",
                "PMDA",
                "External registries"
            ],
            default=[
                "Drugs@FDA",
                "PMDA",
                "External registries"
            ]
        )

        from datetime import date, timedelta

        a, b = st.columns(2)

        start = a.date_input(
            "Начало периода",
            value=date.today() - timedelta(days=90)
        )

        end = b.date_input(
            "Конец периода",
            value=date.today()
        )

        run_international = st.form_submit_button(
            "Обновить международные данные",
            type="primary"
        )

    if run_international:

        if not sources:

            st.warning("Выберите источники")

        elif start > end:

            st.error("Некорректный период")

        else:

            try:

                with st.spinner(
                    "Получение международных данных..."
                ):

                    events, audit, snapshot = (
                        run_international_monitoring(
                            start,
                            end,
                            sources
                        )
                    )

                    st.session_state[
                        "international_events"
                    ] = events

                    st.session_state[
                        "international_audit"
                    ] = audit

                    st.session_state[
                        "international_snapshot"
                    ] = snapshot

            except Exception as error:

                st.error(str(error))

    events = st.session_state.get(
        "international_events"
    )

    audit = st.session_state.get(
        "international_audit"
    )

    if audit is not None:

        st.markdown("**Аудит источников**")

        st.dataframe(
            audit,
            hide_index=True
        )

    if events is not None and not events.empty:

        a, b, c = st.columns(3)

        a.metric(
            "Регуляторные записи",
            len(events)
        )

        b.metric(
            "Продукты (по названию)",
            events["candidate_key"].nunique()
        )

        c.metric(
            "Юрисдикции и страны",
            events["country"].nunique()
        )

        source_counts = (
            events.groupby("registry")
            .size()
            .reset_index(name="count")
        )

        st.plotly_chart(
            px.bar(
                source_counts,
                x="registry",
                y="count",
                title="Распределение записей по источникам",
                labels={
                    "registry": "Источник",
                    "count": "Записи"
                }
            ),
            use_container_width=True
        )

        st.dataframe(
            events,
            hide_index=True,
            column_config={
                "source_url":
                    st.column_config.LinkColumn(
                        "Первичный источник"
                    )
            }
        )

        st.download_button(
            "Выгрузить международные события",
            events.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="international_events.csv",
            mime="text/csv"
        )

    st.divider()

    st.header("Радар перспективных лекарственных продуктов")

    # Клинические данные из сохранённого среза.
    raw_dir = Path(__file__).resolve().parent / "data" / "raw"
    snapshots = sorted(
        raw_dir.glob("clinicaltrials_snapshot_*.json"), reverse=True
    )
    clinical = pd.DataFrame()
    snapshot = None

    if snapshots:
        selected = st.selectbox(
            "Датированный срез ClinicalTrials.gov",
            snapshots, format_func=lambda path: path.name
        )
        snapshot = load_snapshot(str(selected), selected.stat().st_mtime)
        if not snapshot.get("complete"):
            st.warning("Выбранная выгрузка неполная.")
        studies = snapshot.get("studies", [])
        clinical = extract_candidates(studies)
        st.caption("Дата выгрузки: " + snapshot.get("retrieved_at", ""))
    else:
        st.info("Срез ClinicalTrials.gov пока отсутствует.")

    st.subheader("Дополнительные источники")
    include_asian = st.checkbox("Включить азиатские записи", value=True)
    asian = pd.DataFrame()
    if include_asian:
        try:
            asian = load_asian_trials()
        except Exception as error:
            st.warning(f"Азиатские записи: {error}")

    discovery_sources = st.multiselect(
        "Источники независимого поиска",
        ["Drugs@FDA", "ChEMBL", "FDA Purple Book", "External registries"],
        default=["Drugs@FDA", "ChEMBL", "FDA Purple Book", "External registries"]
    )
    discovery_period = st.date_input(
        "Период регуляторных событий FDA",
        value=(date.today() - timedelta(days=30), date.today()),
        max_value=date.today(), key="discovery_period"
    )
    st.caption(
        "Период применяется к Drugs@FDA. ChEMBL — каталог, "
        "импортированные записи имеют собственные даты."
    )
    if st.button("Обновить дополнительные источники"):
        if len(discovery_period) != 2 or not discovery_sources:
            st.error("Выберите источники и диапазон дат.")
        else:
            try:
                with st.spinner("Загрузка дополнительных источников..."):
                    extra, audit = run_discovery(
                        start_date=discovery_period[0].isoformat(),
                        end_date=discovery_period[1].isoformat(),
                        sources=discovery_sources
                    )
                st.session_state["extra_discovery_records"] = extra
                st.session_state["discovery_audit"] = audit
            except Exception as error:
                st.error(f"Ошибка загрузки: {error}")

    if "discovery_audit" in st.session_state:
        st.dataframe(st.session_state["discovery_audit"], hide_index=True)

    extra = st.session_state.get("extra_discovery_records", pd.DataFrame())
    if not extra.empty:
        extra = extra[extra["registry"].isin(discovery_sources) |
                      (~extra["registry"].isin(["Drugs@FDA", "ChEMBL", "FDA Purple Book"])
                       & ("External registries" in discovery_sources))]
        asian = pd.concat([asian, extra], ignore_index=True).fillna("")

    international_df = st.session_state.get(
        "international_events"
    )

    discovery_df = st.session_state.get(
        "extra_records"
    )

    asian = normalize_external_records(
        asian,
        discovery_df,
        international_df
    )

    candidates, evidence = unify_candidates(
        clinical,
        asian
    )

    # Сохраняем обе таблицы для страницы досье.
    st.session_state["radar_candidates"] = candidates
    st.session_state["radar_evidence"] = evidence


    if st.button(
        "Сохранить единый срез радара",
        key="save_unified_radar"
    ):

        if evidence is None or len(evidence) == 0:

            st.warning(
                "Нет записей для сохранения."
            )

        else:

            path = save_radar_snapshot(
                candidates=candidates,
                evidence=evidence
            )

            st.success(
                f"Срез сохранен: {path.name}"
            )


    if candidates.empty:
        st.info("Кандидаты не найдены.")
    else:
        enriched = st.session_state.setdefault("enriched_molecules", {})
        candidates = candidates.copy()
        candidates["modality"] = candidates["candidate_key"].map(
            lambda key: enriched.get(key, {}).get("modality", "unknown")
        )
        st.session_state["radar_candidates"] = candidates
        a, b, c = st.columns(3)
        a.metric("Кандидаты", len(candidates))
        b.metric("Источники", evidence["registry"].nunique())
        c.metric("Записи реестров и баз", len(evidence))

        source_options = sorted(evidence["registry"].unique())
        source_filter = st.multiselect("Реестры и базы", source_options,
                                      default=source_options)
        country_options = sorted({
            country or "Unknown"
            for values in evidence["countries"]
            for country in (values or ["Unknown"])
        })
        country_filter = st.multiselect(
            "География записей", country_options, default=country_options
        )
        selected_evidence = evidence[
            evidence["registry"].isin(source_filter)
            & evidence["countries"].apply(
                lambda values: bool(
                    {v or "Unknown" for v in (values or ["Unknown"])}
                    & set(country_filter)
                )
            )
        ]
        filtered = candidates[
            candidates["candidate_key"].isin(selected_evidence["candidate_key"])
        ].copy()
        modalities = sorted(filtered["modality"].unique())
        selected_modalities = st.multiselect(
            "Модальности", modalities, default=modalities
        )
        filtered = filtered[filtered["modality"].isin(selected_modalities)]
        st.caption(
            "Неизвестные модальности включены по умолчанию. "
            "Записи разных реестров могут относиться к одному исследованию; "
            "страна регулятора не равна стране проведения испытания."
        )
        st.dataframe(filtered, hide_index=True)
        st.download_button(
            "Экспорт радара", filtered.to_csv(index=False).encode("utf-8-sig"),
            "unified_candidates.csv", "text/csv"
        )

        if not filtered.empty:
            st.subheader("Обогащение кандидатов")
            keys = st.multiselect(
                "Продукты для проверки", filtered["candidate_key"].tolist(),
                max_selections=10
            )
            if st.button("Проверить выбранные продукты"):
                if not keys:
                    st.warning("Выберите продукты.")
                else:
                    progress = st.progress(0)
                    for i, key in enumerate(keys):
                        name = candidates.loc[
                            candidates["candidate_key"] == key, "molecule"
                        ].iloc[0]
                        try:
                            with st.spinner(f"Проверка {name}..."):
                                result = enrich_molecule(name)
                                save_enrichment(result)
                                enriched[key] = result
                        except Exception as error:
                            st.error(f"{name}: {error}")
                        progress.progress((i + 1) / len(keys))
                    st.session_state["enriched_molecules"] = enriched
                    st.success("Проверка завершена. Обновите фильтры при необходимости.")

            key = st.selectbox("Записи по кандидату",
                               filtered["candidate_key"].tolist())
            st.dataframe(
                selected_evidence[selected_evidence["candidate_key"] == key],
                hide_index=True,
                column_config={"source_url": st.column_config.LinkColumn("Источник")}
            )
            if key in enriched:
                with st.expander("Данные обогащения"):
                    st.json(enriched[key])
            st.info("Для полного анализа перейдите в раздел «Досье кандидатов».")


elif page == "Интеллектуальный отбор":

    st.header(
        "Интеллектуальный отбор разработок"
    )

    st.caption(
        "MoleculeRadar Intelligence | "
        "AI-assisted Decision Support"
    )

    candidates = st.session_state.get(

        "radar_candidates",

        pd.DataFrame()
    )

    evidence = st.session_state.get(

        "radar_evidence",

        pd.DataFrame()
    )

    if candidates.empty or evidence.empty:

        st.warning(
            "Сначала откройте радар молекул "
            "и загрузите данные мониторинга."
        )

    else:

        st.metric(

            "Доступно продуктов",

            len(candidates)
        )

        st.subheader(
            "Параметры интеллектуального анализа"
        )

        col1, col2, col3 = st.columns(3)

        with col1:

            max_candidates = st.selectbox(

                "Продуктов для AI-скрининга",

                [3, 5, 10, 15, 20],

                index=1
            )

        with col2:

            shortlist_size = st.selectbox(

                "Размер shortlist",

                [3, 4, 5],

                index=2
            )

        with col3:

            dossier_count = st.selectbox(

                "Углубленных досье",

                [1, 2, 3],

                index=0
            )

        generate_analysis = st.checkbox(

            "Автоматически выполнить подробный "
            "AI-анализ итоговых досье",

            value=True
        )

        st.info(
            "Система автоматически оценивает "
            "новизну продукта, клиническую "
            "доказательность, медицинскую потребность, "
            "конкурентные преимущества и риски."
        )

        st.caption(
            "Каждый оцениваемый продукт требует "
            "отдельного платного запроса к LLM. "
            "Подробные досье требуют дополнительных "
            "запросов."
        )

        if st.button(

            "Запустить интеллектуальный отбор",

            type="primary"
        ):

            progress = st.progress(0)

            status = st.empty()

            def update_progress(value, message):

                progress.progress(
                    min(max(value, 0.0), 1.0)
                )

                status.write(message)

            try:

                result = run_intelligent_pipeline(

                    candidates=candidates,

                    evidence=evidence,

                    max_candidates=max_candidates,

                    shortlist_size=shortlist_size,

                    dossier_count=dossier_count,

                    generate_full_analysis=(
                        generate_analysis
                    ),

                    progress_callback=(
                        update_progress
                    )
                )

                st.session_state[
                    "intelligent_result"
                ] = result

                st.success(
                    "Интеллектуальный отбор завершен."
                )

            except Exception as error:

                st.error(
                    f"Ошибка анализа: {error}"
                )

    result = st.session_state.get(
        "intelligent_result"
    )

    if result:

        st.divider()

        st.subheader(
            "Результаты интеллектуального мониторинга"
        )

        a, b, c, d = st.columns(4)

        a.metric(

            "Обнаружено",

            result["total_candidates"]
        )

        b.metric(

            "Оценено AI",

            len(result["assessments"])
        )

        c.metric(

            "Shortlist",

            len(result["shortlist"])
        )

        d.metric(

            "Сформировано досье",

            len(result["dossiers"])
        )

        st.caption(

            "Дата завершения: "

            + result.get("completed_at", "")
        )

        if result.get("not_assessed"):

            st.warning(

                "Не прошли углубленный AI-анализ "
                "из-за ограничения объема выборки: "

                + str(
                    len(result["not_assessed"])
                )

                + ". Это не означает, что продукты "
                "неперспективны."
            )

        st.subheader(
            "Рекомендованные разработки"
        )

        shortlist = result["shortlist"]

        if not shortlist:

            st.warning(
                "Не найдено продуктов с достаточной "
                "подтвержденной новизной, оценкой "
                "и полнотой доказательной базы."
            )

        for row in shortlist:

            with st.container(border=True):

                left, right = st.columns(
                    [3, 1]
                )

                with left:

                    st.markdown(

                        "### " + row["molecule"]
                    )

                    st.caption(
                        row["modality"]
                    )

                with right:

                    score = row["score"]

                    st.metric(

                        "Балл",

                        f"{score:.1f}/100"
                        if score is not None
                        else "Н/Д"
                    )

                st.progress(
                    row["coverage"] / 100
                )

                st.caption(

                    "Полнота оценки: "

                    + str(row["coverage"])

                    + "%"
                )

                st.write(
                    row["summary"]
                )

                st.write(

                    "**Основание отбора:**",

                    row["reason"]
                )

                st.write(

                    "**Новизна:**",

                    row["assessment"][
                        "novelty_reason"
                    ]
                )

                with st.expander(
                    "Подробное обоснование"
                ):

                    st.write(

                        "**Преимущества:**"
                    )

                    for item in row[
                        "assessment"
                    ]["strengths"]:

                        st.write("•", item)

                    st.write(
                        "**Риски:**"
                    )

                    for item in row[
                        "assessment"
                    ]["risks"]:

                        st.write("•", item)

                    st.write(
                        "**Следующий шаг:**"
                    )

                    st.write(

                        row["assessment"][
                            "next_step"
                        ]
                    )

                    st.dataframe(

                        row["score_details"],

                        hide_index=True
                    )

                    st.markdown(
                        "#### Источники"
                    )

                    st.dataframe(

                        [

                            {
                                "ID":
                                    source["source_id"],

                                "Тип":
                                    source["source_type"],

                                "URL":
                                    source["source_url"]
                            }

                            for source in row["sources"]

                        ],

                        hide_index=True,

                        column_config={

                            "URL":

                                st.column_config.LinkColumn()
                        }
                    )

                if st.button(

                    "Открыть досье",

                    key=(
                        "open_ranked_"
                        + row["candidate_key"]
                    )
                ):

                    saved = load_dossiers()

                    match = next(

                        (

                            dossier

                            for dossier in saved

                            if dossier.get(
                                "candidate_key"
                            ) == row["candidate_key"]
                        ),

                        None
                    )

                    if match:

                        st.session_state[
                            "active_dossier"
                        ] = match

                        st.success(
                            "Досье выбрано. "
                            "Перейдите в раздел "
                            "«Досье кандидатов»."
                        )

                    else:

                        st.info(
                            "Углубленное досье "
                            "пока не сформировано. "
                            "Его можно создать вручную."
                        )

        st.divider()

        st.subheader(
            "Сравнительный рейтинг"
        )

        ranking = pd.DataFrame([

            {

                "Продукт":
                    row["molecule"],

                "Модальность":
                    row["modality"],

                "Балл":
                    row["score"],

                "Полнота, %":
                    row["coverage"],

                "Нижняя граница":
                    row["lower_bound"],

                "Верхняя граница":
                    row["upper_bound"],

                "Новизна":
                    row["novelty_status"],

                "Статус":
                    row["status"],

                "Рекомендация":
                    row["recommendation"],

                "Основание":
                    row["reason"]
            }

            for row in result["assessments"]
        ])

        if not ranking.empty:

            st.dataframe(

                ranking,

                hide_index=True
            )

            chart_data = ranking.dropna(
                subset=["Балл"]
            )

            if not chart_data.empty:

                fig = px.bar(

                    chart_data,

                    x="Балл",

                    y="Продукт",

                    color="Статус",

                    orientation="h",

                    title=(
                        "Предварительная "
                        "привлекательность продуктов"
                    ),

                    hover_data=[

                        "Полнота, %",

                        "Новизна",

                        "Нижняя граница",

                        "Верхняя граница"
                    ]
                )

                fig.update_xaxes(
                    range=[0, 100]
                )

                fig.update_yaxes(
                    autorange="reversed"
                )

                st.plotly_chart(

                    fig,

                    use_container_width=True
                )

            st.download_button(

                "Скачать рейтинг CSV",

                ranking.to_csv(
                    index=False
                ).encode("utf-8-sig"),

                "candidate_ranking.csv",

                "text/csv"
            )

        with st.expander(
            "Исключенные продукты"
        ):

            st.dataframe(

                result["excluded"],

                hide_index=True
            )

        with st.expander(
            "Сформированные досье"
        ):

            st.dataframe(

                result["dossiers"],

                hide_index=True
            )

        if result["errors"]:

            with st.expander(

                "Ошибки отдельных запросов",

                expanded=True
            ):

                st.dataframe(

                    result["errors"],

                    hide_index=True
                )

        st.download_button(

            "Скачать полный аналитический выпуск",

            json.dumps(

                result,

                ensure_ascii=False,

                indent=2,

                default=str

            ).encode("utf-8"),

            "intelligent_monitoring.json",

            "application/json"
        )


elif page == "Досье кандидатов":

    st.header("Аналитические досье")

    candidates = st.session_state.get(
        "radar_candidates",
        pd.DataFrame()
    )

    evidence = st.session_state.get(
        "radar_evidence",
        pd.DataFrame()
    )

    saved = load_dossiers()


    # Рекомендации интеллектуального отбора

    if "intelligent_result" not in st.session_state:
        st.session_state[
            "intelligent_result"
        ] = load_latest_ranking()

    intelligent_result = st.session_state.get(
        "intelligent_result", {}
    )

    recommended = intelligent_result.get(
        "shortlist", []
    )

    recommended_keys = [
        row["candidate_key"]
        for row in recommended
    ]

    # Индекс сохраненных досье

    saved_by_key = {}

    for item in saved:

        key = item.get("candidate_key")

        if not key:
            continue

        previous = saved_by_key.get(key)

        if (
            previous is None
            or item.get("created_at", "")
            > previous.get("created_at", "")
            or (
                item.get("created_at", "")
                == previous.get("created_at", "")
                and item.get("ai_analysis")
                and not previous.get("ai_analysis")
            )
        ):

            saved_by_key[key] = item

    if recommended:

        st.subheader(
            "✨ Рекомендовано AI-аналитиком"
        )

        st.caption(
            "Продукты, выделенные по результатам "
            "последнего интеллектуального отбора."
        )

        for position, row in enumerate(
            recommended, start=1
        ):

            key = row["candidate_key"]

            existing_dossier = saved_by_key.get(
                key
            )

            with st.container(border=True):

                left, right = st.columns(
                    [4, 1]
                )

                with left:

                    st.markdown(
                        f"### {position}. "
                        f"{row['molecule']}"
                    )

                    st.caption(
                        row.get(
                            "modality", "unknown"
                        )
                    )

                with right:

                    score = row.get("score")

                    st.metric(
                        "AI-рейтинг",
                        f"{score:.1f}/100"
                        if score is not None
                        else "Н/Д"
                    )

                coverage = row.get(
                    "coverage", 0
                )

                st.progress(
                    min(max(coverage / 100, 0), 1)
                )

                st.caption(
                    f"Полнота оценки: {coverage}%"
                )

                st.write(
                    row.get("summary", "")
                )

                with st.expander(
                    "Почему рекомендован продукт"
                ):

                    st.write(
                        row.get("reason", "")
                    )

                    assessment = row.get(
                        "assessment", {}
                    )

                    st.write(
                        "**Новизна:**",
                        assessment.get(
                            "novelty_reason", ""
                        )
                    )

                    st.write(
                        "**Преимущества:**"
                    )

                    for strength in assessment.get(
                        "strengths", []
                    ):

                        st.write("•", strength)

                    st.write("**Риски:**")

                    for risk in assessment.get(
                        "risks", []
                    ):

                        st.write("•", risk)

                if existing_dossier:

                    if existing_dossier.get(
                        "ai_analysis"
                    ):

                        st.success(
                            "Досье с AI-анализом готово."
                        )

                    else:

                        st.info(
                            "Досье сформировано. "
                            "AI-анализ еще не выполнен."
                        )

                    if st.button(
                        "Открыть досье",
                        key=f"recommended_open_{key}",
                        type="primary"
                    ):

                        st.session_state[
                            "active_dossier"
                        ] = existing_dossier

                        st.rerun()

                else:

                    st.info(
                        "Углубленное досье "
                        "еще не сформировано."
                    )

                    available = (
                        not candidates.empty
                        and not evidence.empty
                        and key in candidates[
                            "candidate_key"
                        ].values
                    )

                    if st.button(
                        "Сформировать досье",
                        key=f"recommended_build_{key}",
                        disabled=not available
                    ):

                        try:

                            with st.spinner(
                                "Формирование досье..."
                            ):

                                candidate = candidates.loc[
                                    candidates[
                                        "candidate_key"
                                    ] == key
                                ].iloc[0].to_dict()

                                dossier = build_dossier(
                                    candidate,
                                    evidence
                                )

                                dossier[
                                    "screening_assessment"
                                ] = row

                                save_dossier(dossier)

                                st.session_state[
                                    "active_dossier"
                                ] = dossier

                            st.rerun()

                        except Exception as error:

                            st.error(
                                f"Ошибка: {error}"
                            )

        st.divider()

    else:

        st.info(
            "Рекомендованные продукты появятся "
            "после интеллектуального отбора."
        )

    st.subheader("Каталог всех досье")

    mode = st.radio(
        "Режим работы",
        [
            "Создать досье",
            "Открыть сохранённое"
        ],
        horizontal=True
    )

    if mode == "Создать досье":

        if candidates.empty:

            st.warning(
                "Сначала откройте радар молекул."
            )

        else:


            all_keys = candidates[
                "candidate_key"
            ].tolist()

            ordered_keys = [

                key
                for key in recommended_keys
                if key in all_keys

            ] + [

                key
                for key in all_keys
                if key not in recommended_keys
            ]

            name_map = dict(zip(
                candidates["candidate_key"],
                candidates["molecule"]
            ))

            selected_key = st.selectbox(

                "Выберите кандидата",

                ordered_keys,

                format_func=lambda key: (

                    "⭐ " + name_map.get(key, key)

                    if key in recommended_keys

                    else name_map.get(key, key)
                )
            )


            if st.button(
                "Сформировать досье",
                type="primary"
            ):

                candidate = candidates.loc[
                    candidates["candidate_key"]
                    == selected_key
                ].iloc[0].to_dict()

                enriched = st.session_state.get(
                    "enriched_molecules", {}
                ).get(selected_key)

                try:

                    with st.spinner(
                        "Сбор данных для досье..."
                    ):

                        dossier = build_dossier(
                            candidate,
                            evidence,
                            enrichment=None
                        )

                        save_dossier(dossier)

                        st.session_state[
                            "active_dossier"
                        ] = dossier

                    st.success("Досье сформировано.")

                except Exception as error:

                    st.error(str(error))

    else:

        if saved:

            index = st.selectbox(
                "Сохранённые досье",
                range(len(saved)),
                format_func=lambda i: (
                    saved[i]["molecule"]
                    + " | "
                    + saved[i]["created_at"][:19]
                )
            )

            if st.button("Открыть досье"):

                st.session_state[
                    "active_dossier"
                ] = saved[index]

        else:

            st.info(
                "Сохранённых досье пока нет."
            )

    dossier = st.session_state.get(
        "active_dossier"
    )

    if dossier:

        st.divider()

        st.title(dossier["molecule"])

        passport = dossier["passport"]

        a, b, c = st.columns(3)

        a.metric(
            "Модальность",
            passport.get(
                "modality", "unknown"
            )
        )

        b.metric(
            "Записи реестров",
            len(dossier["registry_records"])
        )

        c.metric(
            "Публикации",
            len(dossier["publications"])
        )

        st.caption(
            "Сформировано: "
            + dossier["created_at"]
        )

        tabs = st.tabs([
            "Паспорт",
            "Клиника",
            "Регуляторика",
            "Патенты",
            "Производство",
            "Экономика",
            "AI-анализ",
            "Источники"
        ])

        with tabs[0]:

            st.subheader("Паспорт продукта")

            st.write(
                "Показания:",
                passport.get("conditions")
            )

            st.write(
                "Страны:",
                passport.get("countries")
            )

            st.write(
                "Фазы:",
                passport.get("phases")
            )

            st.write(
                "Реестры:",
                passport.get("registries")
            )

            st.subheader("Химическая идентификация")

            for source, result in dossier[
                "chemistry"
            ].items():

                with st.expander(source):

                    st.write(
                        "Статус:",
                        result["status"]
                    )

                    if result.get("data"):

                        st.json(result["data"])

                    elif result.get("error"):

                        st.warning(result["error"])

                    else:

                        st.info(
                            "Сведения не найдены."
                        )

        with tabs[1]:

            st.subheader(
                "Клинические и иные записи реестров"
            )

            st.dataframe(
                dossier["registry_records"],
                hide_index=True,
                column_config={
                    "source_url":
                        st.column_config.LinkColumn(
                            "Источник"
                        )
                }
            )

            st.subheader(
                "Научные публикации"
            )

            for article in dossier[
                "publications"
            ]:

                with st.expander(
                    article.get("title")
                    or "Публикация"
                ):

                    st.write(
                        article.get(
                            "publication_date"
                        )
                    )

                    st.write(
                        article.get("abstract")
                        or "Аннотация недоступна."
                    )

                    if article.get("source_url"):

                        st.markdown(
                            "[Открыть публикацию]("
                            + article["source_url"]
                            + ")"
                        )

        with tabs[2]:

            st.subheader(
                "Регуляторный профиль"
            )

            st.json(dossier["regulatory"])

        with tabs[3]:

            st.subheader(
                "Патентная оценка"
            )

            if dossier.get("patents"):

                st.write(dossier["patents"])

            else:

                st.warning(
                    "Патентная экспертиза "
                    "не завершена. "
                    "Необходимо проверить "
                    "международные семейства, "
                    "РФ и ЕАПВ."
                )

        with tabs[4]:

            st.subheader(
                "Производственная реализуемость"
            )

            if dossier.get("manufacturing"):

                st.write(
                    dossier["manufacturing"]
                )

            else:

                st.info(
                    "Необходима экспертная "
                    "технологическая оценка."
                )


        with tabs[5]:

            st.subheader(
                "Экономический потенциал"
            )

            economics = (

                load_economic_model(
                    dossier["candidate_key"]
                )

                or dossier.get("economics")
            )

            if economics:

                commercial = economics.get(

                    "commercial_metrics",

                    {}
                )

                st.caption(

                    "Статус данных: "

                    + economics.get(
                        "data_status",
                        "Не указан"
                    )
                )

                a, b, c = st.columns(3)

                revenue = commercial.get(
                    "total_revenue"
                )

                npv = commercial.get(
                    "npv"
                )

                roi = commercial.get(
                    "roi"
                )

                a.metric(

                    "Чистая выручка",

                    f"{revenue / 1e6:,.1f} млн ₽"

                    if revenue is not None

                    else "Н/Д"
                )

                b.metric(

                    "NPV",

                    f"{npv / 1e6:,.1f} млн ₽"

                    if npv is not None

                    else "Н/Д"
                )

                c.metric(

                    "ROI",

                    f"{roi:.1%}"

                    if roi is not None

                    else "Н/Д"
                )

                forecast = pd.DataFrame(

                    economics.get(
                        "monthly_forecast", []
                    )
                )

                if not forecast.empty:

                    st.plotly_chart(

                        px.line(

                            forecast,

                            x="month",

                            y="cumulative_cash_flow",

                            title="Денежный поток"
                        ),

                        use_container_width=True
                    )

                scenarios = economics.get(
                    "scenario_summary", []
                )

                if scenarios:

                    st.subheader(
                        "Сравнение сценариев"
                    )

                    st.dataframe(

                        scenarios,

                        hide_index=True
                    )

                bia = economics.get(
                    "bia_metrics", {}
                )

                impact = bia.get(
                    "total_budget_impact"
                )

                if impact is not None:

                    st.metric(

                        "Влияние на бюджет",

                        f"{impact / 1e6:,.1f} млн ₽"
                    )

                with st.expander(
                    "Источники и допущения"
                ):

                    st.write(

                        economics.get(
                            "source_notes"
                        )

                        or "Источники не указаны."
                    )

                    st.json(
                        economics.get(
                            "commercial_inputs", {}
                        )
                    )

            else:

                st.info(
                    "Экономическая оценка "
                    "еще не подготовлена."
                )

        with tabs[6]:

            st.subheader(
                "Аналитическая оценка DeepSeek"
            )

            st.caption(
                "Автоматический анализ не заменяет "
                "экспертную проверку."
            )

            if st.button(
                "Запустить AI-анализ",
                type="primary"
            ):

                if not dossier["sources"]:

                    st.error(
                        "Нет доказательной базы."
                    )

                else:

                    try:

                        with st.spinner(
                            "DeepSeek анализирует "
                            "доказательную базу..."
                        ):

                            analysis = analyze_dossier(
                                dossier
                            )

                            dossier[
                                "ai_analysis"
                            ] = analysis

                            st.session_state[
                                "active_dossier"
                            ] = dossier

                            save_dossier(dossier)

                        st.success(
                            "AI-анализ сохранён."
                        )

                    except Exception as error:

                        st.error(
                            "Ошибка LLM: "
                            + str(error)
                        )

            analysis = dossier.get(
                "ai_analysis"
            )

            if analysis:

                sections = {
                    "Резюме": "summary",
                    "Механизм действия":
                        "mechanism_of_action",
                    "Клиническая оценка":
                        "clinical_assessment",
                    "Безопасность":
                        "safety_assessment",
                    "Конкуренты":
                        "competitive_assessment",
                    "Производство":
                        "manufacturing_assessment",
                    "Патенты":
                        "patent_assessment",
                    "Коммерческий потенциал":
                        "commercial_assessment"
                }

                for title, field in sections.items():

                    st.markdown(
                        f"### {title}"
                    )

                    st.write(
                        analysis.get(field)
                        or "Недостаточно данных"
                    )

                for title, field in {
                    "Риски": "risks",
                    "Пробелы данных": "missing_data",
                    "Следующие шаги": "next_steps"
                }.items():

                    st.markdown(f"### {title}")

                    for item in analysis.get(
                        field, []
                    ):

                        st.write("•", item)

                st.subheader(
                    "Извлечённые факты"
                )

                st.dataframe(
                    analysis["facts"],
                    hide_index=True
                )

                rejected = analysis.get(
                    "rejected_facts", []
                )

                if rejected:

                    st.warning(
                        f"Исключено фактов с "
                        f"некорректными ссылками: "
                        f"{len(rejected)}"
                    )

        with tabs[7]:

            st.subheader(
                "Доказательная база"
            )

            st.dataframe(
                [
                    {
                        "ID": source["source_id"],
                        "Тип": source["source_type"],
                        "URL": source["source_url"]
                    }
                    for source in dossier["sources"]
                ],

                hide_index=True,

                column_config={
                    "URL":
                        st.column_config.LinkColumn()
                }
            )

        st.divider()

        st.subheader(
            "Итоговая рекомендация"
        )

        if dossier.get("recommendation"):

            st.write(
                dossier["recommendation"]
            )

        else:

            st.info(
                "Рекомендация пока не сформирована. "
                "Требуется клиническая, патентная "
                "и экономическая оценка."
            )

        st.download_button(
            "Скачать полное досье JSON",

            json.dumps(
                dossier,
                ensure_ascii=False,
                indent=2,
                default=str
            ).encode("utf-8"),

            file_name=(
                dossier["candidate_key"]
                + "_dossier.json"
            ),

            mime="application/json"
        )



elif page == "Экономическая модель":

    render_economic_page()

elif page == "Динамика разработок":

    st.header("Динамика лекарственных разработок")

    snapshots = list_radar_snapshots()

    if len(snapshots) < 2:

        st.info(
            "Сохраните минимум два среза радара "
            "для сравнения."
        )

    else:

        a, b = st.columns(2)

        old_path = a.selectbox(
            "Предыдущий срез",
            snapshots,
            index=1,
            format_func=lambda p: p.name
        )

        new_path = b.selectbox(
            "Текущий срез",
            snapshots,
            index=0,
            format_func=lambda p: p.name
        )

        if st.button(
            "Сравнить срезы",
            type="primary"
        ):

            if old_path == new_path:

                st.warning(
                    "Выберите два разных среза."
                )

            else:

                result = compare_snapshots(
                    read_snapshot(old_path),
                    read_snapshot(new_path)
                )

                st.session_state["snapshot_comparison"] = {
                    "paths": (str(old_path), str(new_path)),
                    "result": result
                }

        saved = st.session_state.get(
            "snapshot_comparison"
        )

        if saved and saved["paths"] == (
            str(old_path), str(new_path)
        ):

            result = saved["result"]

            changes = result["changes"]
            meta = result["metadata"]

            if not meta["comparable_period"]:

                st.warning(
                    "Срезы охватывают разные "
                    "или неподтвержденные периоды."
                )

            if not meta["comparable_sources"]:

                st.warning(
                    "Наборы источников различаются."
                )

            if meta["coverage_warning"]:

                st.warning(
                    "Покрытие источников ограничено "
                    "или не подтверждено."
                )

            a, b, c = st.columns(3)

            a.metric(
                "Первый срез",
                meta["old_records"]
            )

            b.metric(
                "Второй срез",
                meta["new_records"]
            )

            c.metric(
                "Количество изменений",
                len(changes)
            )

            if changes.empty:

                st.info(
                    "Различий не обнаружено."
                )

            else:

                summary = (
                    changes.groupby("change_type")
                    .size()
                    .reset_index(name="count")
                )

                st.plotly_chart(
                    px.bar(
                        summary,
                        x="change_type",
                        y="count",
                        title="Динамика разработок"
                    ),
                    use_container_width=True
                )

                st.dataframe(
                    changes,
                    hide_index=True
                )

                st.download_button(
                    "Скачать аналитический выпуск",
                    changes.to_csv(
                        index=False
                    ).encode("utf-8-sig"),
                    file_name="monitoring_changes.csv",
                    mime="text/csv"
                )

            st.caption(
                "Отсутствие записи не означает "
                "прекращение разработки."
            )

            with st.expander("Методология сравнения"):

                st.json(meta)

elif page == "Источники и аудит":

    st.header("Источники данных и аудит")

    st.subheader("Подключённые источники")

    st.dataframe(
        [
            {
                "Источник": "ClinicalTrials.gov",
                "Метод": "REST API",
                "Статус": "Подключён"
            },
            {
                "Источник": "China Drug Trials",
                "Метод": "Ручной импорт",
                "Статус": "Требуется верификация"
            },
            {
                "Источник": "jRCT",
                "Метод": "Ручной импорт",
                "Статус": "Частичная верификация"
            }
        ],
        hide_index=True
    )

    st.subheader("Азиатские клинические исследования")

    asian = load_asian_trials()

    if asian.empty:
        st.warning("Азиатские данные не загружены.")

    else:
        st.metric("Записей", len(asian))

        st.metric(
            "Уникальных названий молекул",
            asian["candidate_key"].nunique()
        )

        countries = st.multiselect(
            "Страна",
            sorted(asian["country"].unique()),
            default=sorted(asian["country"].unique())
        )

        filtered = asian[
            asian["country"].isin(countries)
        ]

        st.dataframe(
            filtered,
            hide_index=True,
            column_config={
                "source_url": st.column_config.LinkColumn(
                    "Первоисточник или вторичная база"
                )
            }
        )

        st.download_button(
            "Скачать азиатские записи",
            filtered.to_csv(index=False).encode("utf-8-sig"),
            "asian_trials.csv",
            "text/csv"
        )

