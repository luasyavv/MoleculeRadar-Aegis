
import json
import math

import pandas as pd
import streamlit as st
import plotly.express as px

from analytics.market_forecast import calculate_market_scenarios

from analytics.economic_storage import (
    save_economic_model,
    load_economic_model
)

from processing.dossier import (
    load_dossiers,
    save_dossier
)

from processing.cohort_pipeline import (
    load_candidate_cohort_report
)


# ==================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ==================================================

COLORS = {
    "Базовый": "#4878B8",
    "Пессимистичный": "#D65A63",
    "Оптимистичный": "#299D83"
}


def records(df):
    return json.loads(
        df.to_json(
            orient="records",
            force_ascii=False
        )
    )


def number(value):

    if value is None or pd.isna(value):
        return "Не рассчитывается"

    return f"{value:,.0f}".replace(",", " ")


def money(value):

    if value is None or pd.isna(value):
        return "Не рассчитывается"

    return f"{value / 1e6:,.2f} млн ₽"


def percent(value):

    if value is None or pd.isna(value):
        return "Не рассчитывается"

    return f"{value:.2%}"


def get_candidates():

    ranking = st.session_state.get(
        "intelligent_result"
    ) or {}

    if not ranking:

        try:
            from processing.pipeline import (
                load_latest_ranking
            )

            ranking = load_latest_ranking() or {}

        except (ImportError, OSError, ValueError):
            ranking = {}

    candidates = {}
    recommended = set()

    for item in ranking.get("shortlist", []):

        key = item.get("candidate_key")

        if key:

            candidates[key] = item.get(
                "molecule", key
            )

            recommended.add(key)

    for item in load_dossiers():

        key = item.get("candidate_key")

        if key:

            candidates.setdefault(
                key,
                item.get("molecule", key)
            )

    radar = st.session_state.get(
        "radar_candidates"
    )

    if isinstance(radar, pd.DataFrame):
        radar = radar.to_dict("records")

    if isinstance(radar, list):

        for item in radar:

            key = item.get("candidate_key")

            if key:

                candidates.setdefault(
                    key,
                    item.get("molecule", key)
                )

    return candidates, recommended


# ==================================================
# ОСНОВНАЯ СТРАНИЦА
# ==================================================

def render_economic_page():

    st.header("Экономика российского рынка")

    st.caption(
        "MoleculeRadar | Commercial & Health Economics"
    )

    candidates, recommended = get_candidates()

    if candidates:

        key = st.selectbox(
            "Лекарственный продукт",
            list(candidates),
            format_func=lambda k: (
                "⭐ " + candidates[k]
                if k in recommended
                else candidates[k]
            ),
            key="economic_candidate_v2"
        )

        molecule = candidates[key]

    else:

        molecule = st.text_input(
            "Название лекарственного продукта",
            placeholder="Baxdrostat"
        ).strip()

        if not molecule:

            st.info(
                "Введите название препарата "
                "или сформируйте список кандидатов."
            )

            return

        key = molecule.casefold()

    saved = load_economic_model(key) or {}

    old = saved.get("commercial_inputs") or {}
    old_cohort = saved.get("cohort_inputs") or {}

    def widget(name):
        return f"economic_v2_{key}_{name}"

    result_key = widget("result")

    # ==============================================
    # 1. АВТОМАТИЧЕСКАЯ КОГОРТА
    # ==============================================

    st.subheader("1. Целевая популяция")

    report = st.session_state.get(
        "automatic_cohort_report"
    ) or {}

    report_molecule = str(
        report.get("molecule") or ""
    ).strip().casefold()

    if report_molecule != molecule.strip().casefold():

        report = load_candidate_cohort_report(
            molecule
        ) or {}

    default_population = int(
        old_cohort.get("disease_population", 100000)
    )

    population_source = None

    available_facts = {}

    if report:

        analysis = report.get("analysis") or {}

        with st.expander(
            "Автоматический анализ целевой когорты",
            expanded=True
        ):

            st.markdown("**Клинический профиль**")

            st.write(
                analysis.get(
                    "target_cohort",
                    "Требуется уточнение"
                )
            )

            st.markdown(
                "**Неудовлетворенная потребность**"
            )

            st.write(
                analysis.get("unmet_need", "")
            )

            st.markdown("**Рыночное соответствие**")

            st.write(
                analysis.get("market_assessment", "")
            )

            st.dataframe(
                analysis.get("epidemiology", []),
                hide_index=True
            )

        source_map = {
            item["source_id"]: item
            for item in report.get("sources", [])
            if "source_id" in item
        }

        for i, fact in enumerate(
            analysis.get("epidemiology", [])
        ):

            country = str(
                fact.get("country") or ""
            ).strip().casefold()

            unit = str(
                fact.get("unit") or ""
            ).strip().casefold()

            value = fact.get("value")

            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                and value >= 0
                and fact.get("status") == "reported"
                and fact.get("evidence_verified")
                and country in {
                    "russia",
                    "россия",
                    "рф",
                    "russian federation",
                    "российская федерация"
                }
                and unit in {
                    "patients",
                    "people",
                    "persons",
                    "человек",
                    "пациентов",
                    "пациенты",
                    "чел.",
                    "чел"
                }
            ):

                label = (
                    f"{fact.get('parameter', '')}: "
                    f"{number(value)} | "
                    f"{fact.get('period') or 'год неизвестен'} "
                    f"[{i + 1}]"
                )

                available_facts[label] = {
                    **fact,
                    "source_url": source_map.get(
                        fact.get("source_id"), {}
                    ).get("source_url")
                }

    else:

        st.info(
            "Автоматический отчет для этого препарата "
            "еще не сформирован. Можно использовать "
            "ручные параметры или сначала выполнить "
            "анализ на странице эпидемиологии."
        )

    if available_facts:

        choice = st.selectbox(
            "Найденные показатели численности РФ",
            ["Сценарные или собственные данные"]
            + list(available_facts),
            key=widget("population_source")
        )

        fact = available_facts.get(choice)

        if fact:

            st.write(
                fact.get("population") or
                "Популяция требует уточнения"
            )

            st.caption(
                fact.get("denominator") or
                "Знаменатель требует уточнения"
            )

            if fact.get("source_url"):
                st.write(fact["source_url"])

            confirmed = st.checkbox(
                "Это численность исходной популяции, "
                "а не выборка исследования, госпитализации "
                "или новые случаи за год",
                key=widget(f"confirm_{choice}")
            )

            if confirmed:

                default_population = int(
                    fact["value"]
                )

                population_source = fact

    imported = st.session_state.get(
        "economic_cohort"
    )

    if imported:

        st.info(
            f"Сохраненная когорта: "
            f"{imported.get('disease', '')}. "
            f"Численность: "
            f"{number(imported.get('population'))}."
        )

        st.caption(
            "Не применяйте повторно коэффициенты "
            "клинического соответствия и доступности, "
            "если они уже учтены в этой когорте."
        )

    st.warning(
        "Значения без подтвержденных источников "
        "являются сценарными допущениями. "
        "Начальные значения формы не представляют "
        "фактическую статистику выбранного препарата."
    )

    # ==============================================
    # 2. ФОРМА КОММЕРЧЕСКОЙ МОДЕЛИ
    # ==============================================

    with st.form(widget("commercial_form")):

        a, b, c = st.columns(3)

        pop = a.number_input(
            "Исходная популяция, человек",
            min_value=0,
            value=default_population,
            key=widget(
                f"population_{default_population}"
            )
        )

        eligible = b.number_input(
            "Клиническое соответствие, %",
            min_value=0.0,
            max_value=100.0,
            value=float(
                old_cohort.get(
                    "eligibility_rate", 0.10
                ) * 100
            ),
            key=widget("eligible")
        ) / 100

        access = c.number_input(
            "Доступность терапии, %",
            min_value=0.0,
            max_value=100.0,
            value=float(
                old.get("access_rate", 0.25) * 100
            ),
            key=widget("access")
        ) / 100

        a, b, c = st.columns(3)

        incidence = a.number_input(
            "Новых подходящих пациентов в год",
            min_value=0,
            value=int(
                old.get("annual_incidence", 1000)
            ),
            key=widget("incidence")
        )

        growth = b.number_input(
            "Изменение заболеваемости за год, %",
            min_value=-99.0,
            max_value=100.0,
            value=float(
                old.get("incidence_growth", 0.02) * 100
            ),
            key=widget("growth")
        ) / 100

        share = c.number_input(
            "Пиковая доля новых назначений, %",
            min_value=0.0,
            max_value=100.0,
            value=float(
                old.get("peak_share", 0.15) * 100
            ),
            key=widget("share")
        ) / 100

        cohort_notes = st.text_area(
            "Источники и обоснование целевой популяции",
            value=old_cohort.get("source_notes", ""),
            placeholder=(
                "Эпидемиология, год, показания, "
                "критерии отбора, источники долей"
            ),
            key=widget("cohort_notes")
        )

        # ==========================================
        # ПОТРЕБЛЕНИЕ ПРЕПАРАТА
        # ==========================================

        st.subheader("2. Потребление препарата")

        a, b, c = st.columns(3)

        packs = a.number_input(
            "Упаковок на пациента в месяц",
            min_value=0.01,
            value=float(
                old.get("packs_per_month", 1.0)
            ),
            key=widget("packs")
        )

        course = b.number_input(
            "Длительность курса, месяцев",
            min_value=0,
            max_value=240,
            value=int(
                old.get("course_months", 0)
            ),
            help="0 — хроническая терапия",
            key=widget("course")
        )

        dropout = c.number_input(
            "Прекращение терапии за месяц, %",
            min_value=0.0,
            max_value=100.0,
            value=float(
                old.get(
                    "discontinuation_rate", 0.03
                ) * 100
            ),
            key=widget("dropout")
        ) / 100

        treatment_notes = st.text_area(
            "Дозировка, фасовка, схема и длительность",
            value=saved.get("treatment_notes", ""),
            key=widget("treatment_notes")
        )

        # ==========================================
        # ЖИЗНЕННЫЙ ЦИКЛ
        # ==========================================

        st.subheader("3. Жизненный цикл продукта")

        a, b, c = st.columns(3)

        launch = a.number_input(
            "Год запуска",
            min_value=2026,
            max_value=2050,
            value=int(
                old.get("launch_year", 2029)
            ),
            key=widget("launch")
        )

        years = b.number_input(
            "Горизонт после запуска, лет",
            min_value=1,
            max_value=20,
            value=int(old.get("years", 10)),
            key=widget("years")
        )

        ramp = c.number_input(
            "Выход на пиковую долю, месяцев",
            min_value=1,
            max_value=120,
            value=int(
                old.get("ramp_months", 36)
            ),
            key=widget("ramp")
        )

        a, b = st.columns(2)

        plateau = a.number_input(
            "Продолжительность плато, лет",
            min_value=0,
            max_value=20,
            value=int(
                old.get("plateau_years", 5)
            ),
            key=widget("plateau")
        )

        decline = b.number_input(
            "Снижение доли после плато, % в год",
            min_value=0.0,
            max_value=100.0,
            value=float(
                old.get("annual_decline", 0.06) * 100
            ),
            key=widget("decline")
        ) / 100

        # ==========================================
        # КАНАЛЫ РЕАЛИЗАЦИИ
        # ==========================================

        st.subheader("4. Каналы реализации")

        st.caption(
            "Сумма долей — 100%. "
            "Цена указывается без НДС, "
            "после скидок и возвратов."
        )

        defaults = [
            ("Федеральная льгота", 20.0),
            ("Региональная льгота", 30.0),
            ("Стационары", 20.0),
            ("Розница", 30.0),
            ("Специальные программы", 0.0)
        ]

        old_channels = {
            item["name"]: item
            for item in old.get("channels", [])
        }

        channels = []

        for i, (name, default_share) in enumerate(
            defaults
        ):

            previous = old_channels.get(name, {})

            a, b, c = st.columns([2, 1, 2])

            a.write(name)

            channel_share = b.number_input(
                "Доля, %",
                min_value=0.0,
                max_value=100.0,
                value=float(
                    previous.get(
                        "share", default_share / 100
                    ) * 100
                ),
                key=widget(f"channel_share_{i}")
            ) / 100

            price = c.number_input(
                "Чистая цена упаковки, ₽",
                min_value=0.0,
                value=float(
                    previous.get("net_price", 5000)
                ),
                key=widget(f"channel_price_{i}")
            )

            channels.append({
                "name": name,
                "share": channel_share,
                "net_price": price
            })

        price_notes = st.text_area(
            "Источники цен и обоснование каналов",
            value=saved.get("price_notes", ""),
            placeholder=(
                "ГРЛС, ЖНВЛП, ЕИС, цены аналогов, "
                "сценарные предположения"
            ),
            key=widget("price_notes")
        )

        # ==========================================
        # ИНВЕСТИЦИИ И РАСХОДЫ
        # ==========================================

        st.subheader("5. Инвестиции и расходы")

        a, b, c = st.columns(3)

        cogs = a.number_input(
            "Себестоимость упаковки, ₽",
            min_value=0.0,
            value=float(
                old.get("cogs_per_pack", 1000)
            ),
            key=widget("cogs")
        )

        investment = b.number_input(
            "Начальные инвестиции, млн ₽",
            min_value=0.0,
            value=float(
                old.get(
                    "initial_investment", 100e6
                ) / 1e6
            ),
            key=widget("investment")
        ) * 1e6

        fixed = c.number_input(
            "Постоянные расходы, млн ₽/мес.",
            min_value=0.0,
            value=float(
                old.get(
                    "monthly_fixed_cost", 1e6
                ) / 1e6
            ),
            key=widget("fixed")
        ) * 1e6

        a, b = st.columns(2)

        royalty = a.number_input(
            "Роялти, % выручки",
            min_value=0.0,
            max_value=100.0,
            value=float(
                old.get("royalty_rate", 0.05) * 100
            ),
            key=widget("royalty")
        ) / 100

        discount = b.number_input(
            "Ставка дисконтирования, % в год",
            min_value=0.0,
            max_value=100.0,
            value=float(
                old.get(
                    "annual_discount_rate", 0.15
                ) * 100
            ),
            key=widget("discount")
        ) / 100

        commercial_notes = st.text_area(
            "Обоснование доли рынка и расходов",
            value=saved.get("commercial_notes", ""),
            key=widget("commercial_notes")
        )

        confirmed_inputs = st.checkbox(
            "Подтверждаю использование указанных "
            "параметров для сценарного прогноза",
            key=widget("confirmed_inputs")
        )

        submitted = st.form_submit_button(
            "Рассчитать три коммерческих сценария",
            type="primary"
        )

    # ==============================================
    # ВЫПОЛНЕНИЕ РАСЧЕТА
    # ==============================================

    if submitted:

        if not confirmed_inputs:

            st.warning(
                "Подтвердите исходные параметры модели."
            )

        else:

            if (
                population_source is not None
                and pop != int(
                    population_source["value"]
                )
            ):

                population_source = None

                cohort_notes += (
                    "\nИсходная численность "
                    "изменена пользователем."
                )

            params = {
                "population": pop * eligible,
                "annual_incidence": incidence,
                "incidence_growth": growth,
                "access_rate": access,
                "peak_share": share,
                "packs_per_month": packs,
                "discontinuation_rate": dropout,
                "course_months": course,
                "channels": channels,
                "cogs_per_pack": cogs,
                "royalty_rate": royalty,
                "initial_investment": investment,
                "monthly_fixed_cost": fixed,
                "annual_discount_rate": discount,
                "launch_year": launch,
                "base_year": 2026,
                "years": years,
                "ramp_months": ramp,
                "plateau_years": plateau,
                "annual_decline": decline
            }

            try:

                scenarios = calculate_market_scenarios(
                    params
                )

                base = scenarios["results"]["Базовый"]

                model = {
                    "schema_version": "2.0",
                    "candidate_key": key,
                    "molecule": molecule,
                    "market": "Russia",
                    "currency": "RUB",
                    "data_status":
                        "Предварительная сценарная оценка",

                    "cohort_inputs": {
                        "disease_population": pop,
                        "eligibility_rate": eligible,
                        "population_source":
                            population_source,
                        "source_notes": cohort_notes
                    },

                    "commercial_inputs": params,

                    "commercial_metrics":
                        base["metrics"],

                    "monthly_forecast":
                        records(base["monthly"]),

                    "annual_forecast":
                        records(base["annual"]),

                    "channel_forecast":
                        records(base["channels"]),

                    "scenario_summary":
                        records(scenarios["summary"]),

                    "scenario_forecasts":
                        records(scenarios["forecasts"]),

                    "annual_scenario_forecasts":
                        records(
                            scenarios["annual_forecasts"]
                        ),

                    "scenario_parameters":
                        scenarios["parameters"],

                    "treatment_notes": treatment_notes,
                    "price_notes": price_notes,
                    "commercial_notes": commercial_notes,

                    "source_notes": "\n".join([
                        cohort_notes,
                        treatment_notes,
                        price_notes,
                        commercial_notes
                    ])
                }

                st.session_state[result_key] = model

                st.success(
                    "Коммерческие сценарии рассчитаны"
                )

            except Exception as error:

                st.error(f"Ошибка расчета: {error}")

    model = (
        st.session_state.get(result_key)
        or saved
    )

    if not model or not model.get("annual_forecast"):

        st.info(
            "Заполните исходные параметры "
            "и выполните расчет."
        )

        return

    render_market_results(model, key, widget)


# ==================================================
# ОТОБРАЖЕНИЕ РЕЗУЛЬТАТОВ
# ==================================================

def render_market_results(model, key, widget):

    m = model["commercial_metrics"]

    annual = pd.DataFrame(
        model["annual_forecast"]
    )

    monthly = pd.DataFrame(
        model["monthly_forecast"]
    )

    scenarios = pd.DataFrame(
        model["scenario_summary"]
    )

    annual_scenarios = pd.DataFrame(
        model["annual_scenario_forecasts"]
    )

    st.divider()

    st.header("Результаты экономической оценки")

    st.caption(
        f"{model.get('molecule', '')} | "
        f"{model.get('data_status', '')}"
    )

    st.caption(
        "Показаны результаты последнего выполненного "
        "расчета, а не несохраненных изменений формы."
    )

    a, b, c, d = st.columns(4)

    a.metric(
        "Клинически подходят",
        number(m.get("eligible_population"))
    )

    b.metric(
        "Доступная когорта",
        number(m.get("accessible_population"))
    )

    c.metric(
        "Потребность РФ: первый год",
        number(m.get("annual_medical_need")) + " уп."
    )

    d.metric(
        "Продажи: первый год",
        number(m.get("first_year_packs")) + " уп."
    )

    a, b, c, d = st.columns(4)

    a.metric(
        "Пиковые продажи",
        money(m.get("peak_sales"))
    )

    b.metric(
        "Год пиковых продаж",
        m.get("peak_year", "—")
    )

    c.metric("NPV", money(m.get("npv")))

    d.metric("ROI", percent(m.get("roi")))

    a, b, c, d = st.columns(4)

    a.metric("IRR", percent(m.get("irr")))

    b.metric(
        "Окупаемость, месяцев",
        m["payback_months"]
        if m.get("payback_months") is not None
        else "За горизонтом"
    )

    c.metric(
        "LTV пациента",
        number(m["patient_ltv"]) + " ₽"
        if m.get("patient_ltv") is not None
        else "Не рассчитывается"
    )

    d.metric(
        "Цена при NPV = 0",
        number(m["break_even_net_price"]) + " ₽"
        if m.get("break_even_net_price") is not None
        else "Нет решения"
    )

    tabs = st.tabs([
        "Потребность РФ",
        "Пациенты",
        "Продажи и прибыль",
        "Сценарии",
        "Каналы реализации",
        "Фармакоэкономика",
        "Методология"
    ])

    # ==============================================
    # ПОТРЕБНОСТЬ
    # ==============================================

    with tabs[0]:

        demand = annual.rename(columns={
            "medical_packs":
                "Медицинская потребность",
            "accessible_packs":
                "Доступный рынок",
            "packs":
                "Продажи компании"
        })

        st.plotly_chart(
            px.bar(
                demand,
                x="year",
                y=[
                    "Медицинская потребность",
                    "Доступный рынок",
                    "Продажи компании"
                ],
                barmode="group",
                title="Годовая потребность в упаковках",
                labels={
                    "year": "Год",
                    "value": "Упаковки",
                    "variable": "Уровень рынка"
                }
            ),
            use_container_width=True
        )

        table = annual[[
            "year",
            "new_eligible_cases",
            "new_patients",
            "average_active_patients",
            "medical_packs",
            "accessible_packs",
            "packs"
        ]].rename(columns={
            "year": "Год",
            "new_eligible_cases":
                "Новые подходящие пациенты",
            "new_patients":
                "Новые пациенты компании",
            "average_active_patients":
                "Среднее число пациентов на терапии",
            "medical_packs":
                "Медицинская потребность, уп.",
            "accessible_packs":
                "Доступный рынок, уп.",
            "packs":
                "Продажи компании, уп."
        })

        st.dataframe(
            table.round(2),
            hide_index=True
        )

    # ==============================================
    # ПАЦИЕНТЫ
    # ==============================================

    with tabs[1]:

        patients = monthly.rename(columns={
            "new_patients": "Новые",
            "continued_patients": "Продолжающие",
            "discontinued_patients":
                "Прекратившие лечение",
            "completed_patients":
                "Завершившие курс"
        })

        st.plotly_chart(
            px.area(
                patients,
                x="month",
                y=["Продолжающие", "Новые"],
                title="Динамика пациентов на терапии",
                labels={
                    "month": "Месяц после запуска",
                    "value": "Пациенты",
                    "variable": "Категория"
                }
            ),
            use_container_width=True
        )

        st.plotly_chart(
            px.line(
                patients,
                x="month",
                y=[
                    "Прекратившие лечение",
                    "Завершившие курс"
                ],
                title="Выбытие пациентов"
            ),
            use_container_width=True
        )

    # ==============================================
    # ФИНАНСЫ
    # ==============================================

    with tabs[2]:

        finance = annual.rename(columns={
            "revenue": "Выручка",
            "gross_profit": "Валовая прибыль",
            "cash_flow": "Денежный поток"
        })

        st.plotly_chart(
            px.line(
                finance,
                x="year",
                y=[
                    "Выручка",
                    "Валовая прибыль",
                    "Денежный поток"
                ],
                title="Финансовая динамика",
                labels={
                    "year": "Год",
                    "value": "Рубли",
                    "variable": "Показатель"
                }
            ),
            use_container_width=True
        )

        fig = px.line(
            monthly,
            x="month",
            y="cumulative_cash_flow",
            title="Накопленный денежный поток",
            labels={
                "month": "Месяц после запуска",
                "cumulative_cash_flow": "Рубли"
            }
        )

        fig.add_hline(
            y=0,
            line_dash="dash"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.metric(
            "Выручка за весь горизонт",
            money(m.get("total_revenue"))
        )

    # ==============================================
    # СЦЕНАРИИ
    # ==============================================

    with tabs[3]:

        st.plotly_chart(
            px.line(
                annual_scenarios,
                x="year",
                y="revenue",
                color="scenario",
                color_discrete_map=COLORS,
                title="Жизненный цикл продаж",
                labels={
                    "year": "Год",
                    "revenue": "Выручка, ₽",
                    "scenario": "Сценарий"
                }
            ),
            use_container_width=True
        )

        summary = scenarios[[
            "scenario",
            "peak_sales",
            "total_revenue",
            "npv",
            "roi",
            "irr",
            "payback_months"
        ]].rename(columns={
            "scenario": "Сценарий",
            "peak_sales": "Пиковые продажи, ₽",
            "total_revenue": "Выручка, ₽",
            "npv": "NPV, ₽",
            "roi": "ROI",
            "irr": "IRR",
            "payback_months":
                "Окупаемость, мес."
        })

        st.dataframe(
            summary,
            hide_index=True,
            column_config={
                "ROI":
                    st.column_config.NumberColumn(
                        format="percent"
                    ),
                "IRR":
                    st.column_config.NumberColumn(
                        format="percent"
                    )
            }
        )

        with st.expander(
            "Параметры трех сценариев"
        ):

            st.json(model["scenario_parameters"])

        st.caption(
            "Сценарные множители заданы в "
            "analytics/market_forecast.py. "
            "Они не являются статистическими "
            "доверительными интервалами."
        )

    # ==============================================
    # КАНАЛЫ
    # ==============================================

    with tabs[4]:

        channel_df = pd.DataFrame(
            model["channel_forecast"]
        )

        if channel_df["revenue"].sum() > 0:

            st.plotly_chart(
                px.pie(
                    channel_df,
                    names="channel",
                    values="revenue",
                    hole=0.45,
                    title="Выручка по каналам реализации"
                ),
                use_container_width=True
            )

        st.dataframe(
            channel_df.rename(columns={
                "channel": "Канал",
                "share": "Доля",
                "net_price": "Чистая цена, ₽",
                "packs": "Упаковки",
                "revenue": "Выручка, ₽"
            }),
            hide_index=True
        )

    # ==============================================
    # ФАРМАКОЭКОНОМИКА
    # ==============================================

    with tabs[5]:

        render_health_economics(
            model, widget
        )

    # ==============================================
    # МЕТОДОЛОГИЯ
    # ==============================================

    with tabs[6]:

        st.markdown("**Источники и допущения**")

        st.write(
            model.get("source_notes", "").strip()
            or "Использованы сценарные параметры. "
               "Первичные источники не указаны."
        )

        population_source = model.get(
            "cohort_inputs", {}
        ).get("population_source")

        if population_source:

            st.markdown(
                "**Источник исходной численности**"
            )

            st.json(population_source)

        st.markdown(
            "**Ограничения коммерческой модели**"
        )

        st.write(
            "• Один старт лечения на пациента.\n\n"
            "• Постоянный месячный риск прекращения.\n\n"
            "• Запуск препарата с января.\n\n"
            "• Начальная когорта постепенно включается "
            "в лечение.\n\n"
            "• Доля рынка относится к новым назначениям.\n\n"
            "• Не учитываются инфляция, налог на прибыль "
            "и оборотный капитал.\n\n"
            "• Объемы упаковок представлены "
            "математическими ожиданиями."
        )

        st.markdown(
            "**Исходные параметры расчета**"
        )

        st.json(model["commercial_inputs"])

    # ==============================================
    # ЭКСПОРТ
    # ==============================================

    st.divider()

    st.subheader("Экспорт и сохранение")

    a, b, c = st.columns(3)

    a.download_button(
        "Годовой прогноз CSV",
        annual.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name=f"{key}_annual.csv",
        mime="text/csv",
        key=widget("export_annual")
    )

    b.download_button(
        "Помесячный прогноз CSV",
        monthly.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name=f"{key}_monthly.csv",
        mime="text/csv",
        key=widget("export_monthly")
    )

    c.download_button(
        "Экономическое досье JSON",
        json.dumps(
            model,
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        ).encode("utf-8"),
        file_name=f"{key}_economics.json",
        mime="application/json",
        key=widget("export_json")
    )

    if st.button(
        "Сохранить экономическую оценку в досье",
        type="primary",
        key=widget("save")
    ):

        try:

            path = save_economic_model(
                key, model
            )

            dossier = next(
                (
                    item
                    for item in load_dossiers()
                    if item.get("candidate_key") == key
                ),
                None
            )

            if dossier:

                dossier["economics"] = model

                dossier["economics_updated"] = True

                dossier["ai_analysis_stale"] = True
                dossier["portfolio_assessment_stale"] = True
                save_dossier(dossier)

                active = st.session_state.get(
                    "active_dossier"
                )

                if (
                    active
                    and active.get("candidate_key") == key
                ):

                    st.session_state[
                        "active_dossier"
                    ] = dossier

                st.success(
                    "Экономическая оценка "
                    "добавлена в досье."
                )

                st.caption(
                    "Текст AI-анализа требует "
                    "обновления с учетом новой экономики."
                )

            else:

                st.success(
                    "Экономическая модель сохранена. "
                    "Она будет доступна при создании досье."
                )

            st.caption(str(path))

        except Exception as error:

            st.error(
                f"Ошибка сохранения: {error}"
            )


# ==================================================
# ФАРМАКОЭКОНОМИКА
# ==================================================

def render_health_economics(model, widget):

    st.subheader(
        "Клинико-экономическая эффективность"
    )

    st.caption(
        "Перспектива плательщика. "
        "Все затраты и эффекты должны относиться "
        "к сопоставимым пациентам и годовому горизонту."
    )

    previous = model.get(
        "pharmacoeconomic_inputs"
    ) or {}

    with st.form(widget("health_form")):

        a, b = st.columns(2)

        standard_cost = a.number_input(
            "Годовые затраты стандартной терапии, ₽",
            min_value=0.0,
            value=float(
                previous.get("standard_cost", 30000)
            ),
            key=widget("standard_cost")
        )

        new_cost = b.number_input(
            "Годовые затраты новой терапии, ₽",
            min_value=0.0,
            value=float(
                previous.get("new_cost", 55000)
            ),
            key=widget("new_cost")
        )

        known_costs = st.checkbox(
            "Подтверждаю использование этих затрат",
            value=bool(
                previous.get("known_costs", False)
            ),
            key=widget("known_costs")
        )

        st.markdown(
            "**Клиническая эффективность**"
        )

        known_effect = st.checkbox(
            "Есть сопоставимые показатели эффективности",
            value=bool(
                previous.get("known_effect", False)
            ),
            key=widget("known_effect")
        )

        effect_unit = st.text_input(
            "Единица положительного эффекта",
            value=previous.get(
                "effect_unit",
                "мм рт. ст. снижения САД"
            ),
            key=widget("effect_unit")
        )

        a, b = st.columns(2)

        e0 = a.number_input(
            "Эффект стандартной терапии",
            min_value=0.0,
            value=float(previous.get("e0", 0)),
            key=widget("e0")
        )

        e1 = b.number_input(
            "Эффект новой терапии",
            min_value=0.0,
            value=float(previous.get("e1", 0)),
            key=widget("e1")
        )

        st.markdown("**Риски и осложнения**")

        known_risk = st.checkbox(
            "Есть сопоставимые годовые риски событий",
            value=bool(
                previous.get("known_risk", False)
            ),
            key=widget("known_risk")
        )

        event_name = st.text_input(
            "Клиническое событие или осложнение",
            value=previous.get("event_name", ""),
            placeholder="Например, инсульт",
            key=widget("event_name")
        )

        a, b, c = st.columns(3)

        risk0 = a.number_input(
            "Риск при стандартной терапии, %",
            min_value=0.0,
            max_value=100.0,
            value=float(
                previous.get("risk0", 0) * 100
            ),
            key=widget("risk0")
        ) / 100

        risk1 = b.number_input(
            "Риск при новой терапии, %",
            min_value=0.0,
            max_value=100.0,
            value=float(
                previous.get("risk1", 0) * 100
            ),
            key=widget("risk1")
        ) / 100

        event_cost = c.number_input(
            "Стоимость одного события, ₽",
            min_value=0.0,
            value=float(
                previous.get("event_cost", 0)
            ),
            key=widget("event_cost")
        )

        include_event_cost = st.checkbox(
            "Добавить ожидаемые расходы на событие "
            "(если они еще не включены в затраты)",
            value=bool(
                previous.get(
                    "include_event_cost", False
                )
            ),
            key=widget("include_event_cost")
        )

        st.markdown("**Качество жизни**")

        known_qaly = st.checkbox(
            "Есть сопоставимые годовые QALY",
            value=bool(
                previous.get("known_qaly", False)
            ),
            key=widget("known_qaly")
        )

        a, b = st.columns(2)

        qaly0 = a.number_input(
            "QALY при стандартной терапии",
            max_value=1.0,
            value=float(previous.get("qaly0", 0)),
            key=widget("qaly0")
        )

        qaly1 = b.number_input(
            "QALY при новой терапии",
            max_value=1.0,
            value=float(previous.get("qaly1", 0)),
            key=widget("qaly1")
        )

        notes = st.text_area(
            "Компаратор, источники, популяция, "
            "горизонт и ограничения",
            value=previous.get("source_notes", ""),
            key=widget("health_notes")
        )

        submitted = st.form_submit_button(
            "Рассчитать фармакоэкономику и BIA"
        )

    if submitted:

        if not known_costs:

            st.warning(
                "Подтвердите использование затрат."
            )

        elif known_risk and not event_name.strip():

            st.warning(
                "Укажите оцениваемое клиническое событие."
            )

        else:

            c0 = standard_cost
            c1 = new_cost

            if known_risk and include_event_cost:

                c0 += risk0 * event_cost

                c1 += risk1 * event_cost

            delta_cost = c1 - c0

            delta_effect = (
                e1 - e0
                if known_effect
                else None
            )

            delta_qaly = (
                qaly1 - qaly0
                if known_qaly
                else None
            )

            arr = (
                risk0 - risk1
                if known_risk
                else None
            )

            if arr is not None and abs(arr) < 1e-10:
                arr = 0.0

            def ratio(a, b):

                if b is None or abs(b) < 1e-10:
                    return None

                return a / b

            def classification(effect):

                if effect is None:
                    return "Нет сопоставимых данных"

                if abs(effect) < 1e-10:
                    effect = 0

                if effect >= 0 and delta_cost <= 0:

                    if effect > 0 or delta_cost < 0:
                        return "Новая терапия доминирует"

                if effect <= 0 and delta_cost >= 0:

                    if effect < 0 or delta_cost > 0:
                        return "Новая терапия уступает"

                if effect > 0:
                    return (
                        "Дополнительный эффект "
                        "за дополнительные затраты"
                    )

                if effect < 0:
                    return (
                        "Снижение затрат "
                        "и эффективности"
                    )

                return "Одинаковый эффект"

            results = {
                "standard_total_cost": c0,
                "new_total_cost": c1,
                "delta_cost": delta_cost,
                "effect_unit": effect_unit,

                "cer_standard":
                    ratio(c0, e0)
                    if known_effect else None,

                "cer_new":
                    ratio(c1, e1)
                    if known_effect else None,

                "icer":
                    ratio(delta_cost, delta_effect),

                "icur":
                    ratio(delta_cost, delta_qaly),

                "effect_classification":
                    classification(delta_effect),

                "qaly_classification":
                    classification(delta_qaly),

                "arr": arr,

                "rr":
                    risk1 / risk0
                    if known_risk and risk0 > 0
                    else None,

                "nnt":
                    math.ceil(1 / arr - 1e-10)
                    if arr is not None and arr > 0
                    else None,

                "nnh":
                    math.ceil(1 / abs(arr) - 1e-10)
                    if arr is not None and arr < 0
                    else None,

                "event_name": event_name
            }

            # ======================================
            # АНАЛИЗ ВЛИЯНИЯ НА БЮДЖЕТ
            # ======================================

            df = pd.DataFrame(
                model["monthly_forecast"]
            )

            df["baseline_budget"] = (
                df["accessible_patients"] * c0 / 12
            )

            df["new_budget"] = (
                df["baseline_budget"]
                + df["active_patients"]
                * (c1 - c0) / 12
            )

            df["budget_impact"] = (
                df["new_budget"]
                - df["baseline_budget"]
            )

            bia = df.groupby(
                "year",
                as_index=False
            )[[
                "baseline_budget",
                "new_budget",
                "budget_impact"
            ]].sum()

            model["pharmacoeconomic_inputs"] = {
                "standard_cost": standard_cost,
                "new_cost": new_cost,
                "known_costs": known_costs,
                "known_effect": known_effect,
                "effect_unit": effect_unit,
                "e0": e0,
                "e1": e1,
                "known_risk": known_risk,
                "event_name": event_name,
                "risk0": risk0,
                "risk1": risk1,
                "event_cost": event_cost,
                "include_event_cost":
                    include_event_cost,
                "known_qaly": known_qaly,
                "qaly0": qaly0,
                "qaly1": qaly1,
                "source_notes": notes
            }

            model["pharmacoeconomic_results"] = results

            model["bia_forecast"] = records(bia)

            model["bia_metrics"] = {
                "total_budget_impact":
                    float(bia["budget_impact"].sum()),

                "baseline_budget":
                    float(bia["baseline_budget"].sum()),

                "new_budget":
                    float(bia["new_budget"].sum())
            }

            st.session_state[
                widget("result")
            ] = model

            st.success(
                "Фармакоэкономическая оценка рассчитана"
            )

    result = model.get(
        "pharmacoeconomic_results"
    )

    if not result:

        st.info(
            "Для расчета CER, ICER, CUA и BIA "
            "необходимо указать затраты и доступные "
            "клинические показатели."
        )

        return

    def display(value, suffix):

        if value is None:
            return "Не рассчитывается"

        return f"{number(value)} {suffix}"

    a, b, c = st.columns(3)

    a.metric(
        "Разница годовых затрат",
        display(result["delta_cost"], "₽")
    )

    b.metric(
        "ICER",
        display(
            result["icer"],
            "₽/" + result["effect_unit"]
        )
    )

    c.metric(
        "ICUR",
        display(result["icur"], "₽/QALY")
    )

    a, b = st.columns(2)

    a.metric(
        "CER стандартной терапии",
        display(
            result["cer_standard"],
            "₽/" + result["effect_unit"]
        )
    )

    b.metric(
        "CER новой терапии",
        display(
            result["cer_new"],
            "₽/" + result["effect_unit"]
        )
    )

    st.write(
        result["effect_classification"]
    )

    if result["arr"] is not None:

        st.markdown(
            f"**Событие: {result['event_name']}**"
        )

        a, b, c, d = st.columns(4)

        a.metric(
            "Абсолютное снижение риска",
            f"{result['arr'] * 100:.2f} п.п."
        )

        b.metric(
            "Относительный риск",
            f"{result['rr']:.3f}"
            if result.get("rr") is not None
            else "Не рассчитывается"
        )

        c.metric(
            "NNT",
            result["nnt"]
            if result["nnt"] is not None
            else "Не применимо"
        )

        d.metric(
            "NNH",
            result["nnh"]
            if result["nnh"] is not None
            else "Не применимо"
        )

    st.subheader(
        "Влияние на бюджет здравоохранения"
    )

    bia = pd.DataFrame(
        model["bia_forecast"]
    )

    st.metric(
        "Изменение бюджета за весь горизонт",
        money(
            model["bia_metrics"][
                "total_budget_impact"
            ]
        )
    )

    chart = bia.rename(columns={
        "baseline_budget": "Текущая терапия",
        "new_budget": "Внедрение кандидата"
    })

    st.plotly_chart(
        px.bar(
            chart,
            x="year",
            y=[
                "Текущая терапия",
                "Внедрение кандидата"
            ],
            barmode="group",
            title="Расходы системы здравоохранения",
            labels={
                "year": "Год",
                "value": "Затраты, ₽",
                "variable": "Стратегия"
            }
        ),
        use_container_width=True
    )

    st.dataframe(
        bia.rename(columns={
            "year": "Год",
            "baseline_budget":
                "Текущий бюджет, ₽",
            "new_budget":
                "Бюджет после внедрения, ₽",
            "budget_impact":
                "Изменение бюджета, ₽"
        }),
        hide_index=True
    )

    st.caption(
        "Упрощенная модель BIA: одна доступная "
        "когорта в обеих стратегиях, замещение "
        "стандартной терапии новой и равномерное "
        "распределение годовых затрат по месяцам. "
        "Отрицательное изменение бюджета "
        "означает экономию."
    )

    if previous.get("source_notes") or submitted:

        current_notes = model.get(
            "pharmacoeconomic_inputs", {}
        ).get("source_notes")

        if current_notes:

            with st.expander(
                "Источники клинико-экономической оценки"
            ):

                st.write(current_notes)
