
import json
import pandas as pd
import streamlit as st
import plotly.express as px

from processing.dossier import save_dossier

from llm.portfolio_analysis import (
    analyze_portfolio
)


def show_content(value):

    if value is None or value == [] or value == {}:

        st.caption(
            "Данные требуют дополнительной экспертизы."
        )

    elif isinstance(value, dict):

        for key, item in value.items():

            st.markdown(
                "**" + key.replace("_", " ") + "**"
            )

            show_content(item)

    elif isinstance(value, list):

        if all(
            isinstance(item, dict)
            for item in value
        ):

            st.dataframe(
                pd.DataFrame(value),
                hide_index=True
            )

        else:

            for item in value:
                st.write("•", item)

    else:

        st.write(value)


def metric_number(value, suffix=""):

    if value is None:
        return "Не оценено"

    return f"{value:,.1f}{suffix}"


def render_portfolio(dossier):

    assessment = dossier.get(
        "portfolio_assessment"
    ) or {}

    key = dossier["candidate_key"]

    if st.button(
        "Выполнить итоговую оценку кандидата",
        type="primary",
        key=f"portfolio_run_{key}"
    ):

        try:

            with st.spinner(
                "Клиническая и коммерческая оценка..."
            ):

                assessment = analyze_portfolio(
                    dossier
                )

                dossier["portfolio_assessment"] = (
                    assessment
                )

                dossier["portfolio_assessment_stale"] = (
                    False
                )

                save_dossier(dossier)

                st.session_state[
                    "active_dossier"
                ] = dossier

                st.success(
                    "Итоговая оценка сохранена"
                )

        except Exception as error:

            st.error(
                f"Ошибка скоринга: {error}"
            )

    if not assessment:

        st.info(
            "Выполните итоговую оценку после "
            "заполнения клинических и рыночных данных."
        )

        return

    if (
        dossier.get("ai_analysis_stale")
        or dossier.get("portfolio_assessment_stale")
    ):

        st.warning(
            "Часть аналитических заключений "
            "может требовать обновления после "
            "изменения исходных данных."
        )

    clinical = assessment["clinical"]
    commercial = assessment["commercial"]

    a, b = st.columns(2)

    with a:

        st.metric(
            "Клиническая привлекательность",
            metric_number(
                clinical["score"], "/100"
            )
        )

        st.progress(
            clinical["coverage"] / 100,
            text=(
                f"Полнота оценки: "
                f"{clinical['coverage']:.0f}%"
            )
        )

        st.caption(
            f"Диапазон при неопределенных критериях: "
            f"{clinical['lower_bound']:.1f}–"
            f"{clinical['upper_bound']:.1f}"
        )

    with b:

        st.metric(
            "Коммерческая привлекательность",
            metric_number(
                commercial["score"], "/100"
            )
        )

        st.progress(
            commercial["coverage"] / 100,
            text=(
                f"Полнота оценки: "
                f"{commercial['coverage']:.0f}%"
            )
        )

        st.caption(
            f"Диапазон при неопределенных критериях: "
            f"{commercial['lower_bound']:.1f}–"
            f"{commercial['upper_bound']:.1f}"
        )

    st.subheader(
        "Рекомендация для портфеля"
    )

    st.write(
        "**" + assessment["decision"] + "**"
    )

    st.write(assessment["rationale"])

    if (
        clinical["score"] is not None
        and commercial["score"] is not None
    ):

        df = pd.DataFrame([{
            "molecule": dossier["molecule"],
            "clinical": clinical["score"],
            "commercial": commercial["score"]
        }])

        fig = px.scatter(
            df,
            x="commercial",
            y="clinical",
            text="molecule",
            range_x=[0, 100],
            range_y=[0, 100],
            title="Матрица портфельного приоритета",
            labels={
                "clinical":
                    "Клиническая привлекательность",
                "commercial":
                    "Коммерческая привлекательность"
            }
        )

        fig.add_vrect(
            x0=70,
            x1=100,
            fillcolor="#299D83",
            opacity=0.07,
            line_width=0
        )

        fig.add_hrect(
            y0=70,
            y1=100,
            fillcolor="#299D83",
            opacity=0.07,
            line_width=0
        )

        fig.add_vline(
            x=70,
            line_dash="dash"
        )

        fig.add_hline(
            y=70,
            line_dash="dash"
        )

        fig.update_traces(
            marker=dict(size=17),
            textposition="top center"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    with st.expander(
        "Обоснование оценок по критериям"
    ):

        details = pd.DataFrame(
            clinical["details"]
            + commercial["details"]
        )

        st.dataframe(
            details[[
                "label",
                "weight",
                "score",
                "rationale",
                "source_ids"
            ]],
            hide_index=True
        )

    a, b = st.columns(2)

    with a:

        st.markdown("**Ключевые преимущества**")

        show_content(
            assessment.get("key_advantages")
        )

    with b:

        st.markdown("**Ключевые риски**")

        show_content(
            assessment.get("key_risks")
        )

    st.markdown("**Следующие действия**")

    show_content(
        assessment.get("next_steps")
    )


def render_dossier(dossier):

    molecule = dossier.get(
        "molecule", "Лекарственный продукт"
    )

    key = dossier.get(
        "candidate_key", molecule.casefold()
    )

    passport = dossier.get("passport") or {}

    market = dossier.get(
        "market_context"
    ) or {}

    economics = dossier.get(
        "economics"
    ) or {}

    ai = dossier.get(
        "ai_analysis"
    ) or {}

    st.caption(
        "MOLECULERADAR / ANALYTICAL DOSSIER"
    )

    st.title(molecule)

    st.caption(
        f"Аналитическое досье | "
        f"{dossier.get('created_at', '')}"
    )

    if ai.get("summary"):

        st.write(ai["summary"])

    render_portfolio(dossier)

    st.divider()

    tabs = st.tabs([
        "Паспорт",
        "Когорта",
        "Клиника",
        "Конкуренты",
        "Патенты и производство",
        "Экономика",
        "Источники"
    ])

    # ===================================
    # ПАСПОРТ
    # ===================================

    with tabs[0]:

        st.subheader("Паспорт продукта")

        show_content(passport)

        st.subheader("Механизм действия")

        show_content(
            ai.get("mechanism_of_action")
        )

        with st.expander(
            "Химические и молекулярные свойства"
        ):

            show_content(
                dossier.get("chemistry")
            )

        with st.expander(
            "Регуляторные сведения"
        ):

            show_content(
                dossier.get("regulatory")
            )

    # ===================================
    # КОГОРТА
    # ===================================

    with tabs[1]:

        cohort = market.get(
            "cohort_analysis"
        ) or {}

        st.subheader("Целевая популяция")

        show_content(
            cohort.get("target_cohort")
        )

        st.subheader(
            "Неудовлетворенная потребность"
        )

        show_content(
            cohort.get("unmet_need")
        )

        a, b = st.columns(2)

        with a:

            st.markdown(
                "**Критерии включения**"
            )

            show_content(
                cohort.get("inclusion_criteria")
            )

        with b:

            st.markdown(
                "**Критерии исключения**"
            )

            show_content(
                cohort.get("exclusion_criteria")
            )

        metrics = economics.get(
            "commercial_metrics"
        ) or {}

        if metrics:

            eligible = metrics.get(
                "eligible_population"
            )

            accessible = metrics.get(
                "accessible_population"
            )

            initial = (
                economics.get("cohort_inputs")
                or {}
            ).get("disease_population")

            if (
                initial is not None
                and eligible is not None
                and accessible is not None
            ):

                funnel = pd.DataFrame({
                    "stage": [
                        "Исходная популяция",
                        "Клинически подходят",
                        "Доступная когорта"
                    ],
                    "patients": [
                        initial,
                        eligible,
                        accessible
                    ]
                })

                st.plotly_chart(
                    px.funnel(
                        funnel,
                        x="patients",
                        y="stage",
                        title="Воронка целевой популяции"
                    ),
                    use_container_width=True
                )

                st.caption(
                    economics.get("data_status", "")
                )

        with st.expander(
            "Эпидемиологические источники"
        ):

            show_content(
                cohort.get("epidemiology")
            )

            show_content(
                market.get("russian_epidemiology")
            )

    # ===================================
    # КЛИНИКА
    # ===================================

    with tabs[2]:

        st.subheader(
            "Клиническая эффективность"
        )

        show_content(
            ai.get("clinical_assessment")
        )

        st.subheader(
            "Безопасность и ограничения"
        )

        show_content(
            ai.get("safety_assessment")
        )

        with st.expander(
            "Клинические исследования",
            expanded=True
        ):

            show_content(
                dossier.get("registry_records")
            )

        with st.expander(
            "Детализированные результаты КИ"
        ):

            show_content(
                dossier.get("trial_details")
            )

        with st.expander(
            "Научные публикации"
        ):

            show_content(
                dossier.get("publications")
            )

    # ===================================
    # КОНКУРЕНТЫ
    # ===================================

    with tabs[3]:

        st.subheader(
            "Конкурентная среда"
        )

        show_content(
            ai.get("competitive_assessment")
        )

        cohort = market.get(
            "cohort_analysis"
        ) or {}

        st.markdown(
            "**Существующая терапия**"
        )

        show_content(
            cohort.get("current_therapy")
        )

        st.markdown(
            "**Перспективные конкуренты**"
        )

        show_content(
            cohort.get("competitors")
        )

        st.subheader(
            "Российские ценовые ориентиры"
        )

        show_content(
            market.get("market_benchmarks")
            or market.get("competitor_prices")
        )

        st.caption(
            "Розничные цены не эквивалентны "
            "чистой выручке производителя. "
            "Сопоставимость препаратов "
            "требует клинического подтверждения."
        )

    # ===================================
    # ПАТЕНТЫ И ПРОИЗВОДСТВО
    # ===================================

    with tabs[4]:

        st.subheader(
            "Патентный ландшафт"
        )

        show_content(
            dossier.get("patents")
        )

        show_content(
            ai.get("patent_assessment")
        )

        st.subheader(
            "Производственная реализуемость"
        )

        show_content(
            dossier.get("manufacturing")
        )

        show_content(
            ai.get("manufacturing_assessment")
        )

    # ===================================
    # ЭКОНОМИКА
    # ===================================

    with tabs[5]:

        if not economics:

            st.info(
                "Выполните расчет в разделе "
                "«Экономическая модель» "
                "и сохраните его в досье."
            )

        else:

            st.caption(
                economics.get("data_status", "")
            )

            m = economics.get(
                "commercial_metrics"
            ) or {}

            a, b, c = st.columns(3)

            a.metric(
                "Потребность РФ, уп.",
                metric_number(
                    m.get("annual_medical_need")
                )
            )

            peak = m.get("peak_sales")

            b.metric(
                "Пиковые продажи",
                metric_number(
                    peak / 1e6
                    if peak is not None else None,
                    " млн ₽"
                )
            )

            npv = m.get("npv")

            c.metric(
                "NPV",
                metric_number(
                    npv / 1e6
                    if npv is not None else None,
                    " млн ₽"
                )
            )

            forecast = pd.DataFrame(
                economics.get(
                    "annual_scenario_forecasts"
                ) or []
            )

            if (
                not forecast.empty
                and {
                    "year",
                    "revenue",
                    "scenario"
                }.issubset(forecast.columns)
            ):

                st.plotly_chart(
                    px.line(
                        forecast,
                        x="year",
                        y="revenue",
                        color="scenario",
                        title="Прогноз жизненного цикла",
                        labels={
                            "year": "Год",
                            "revenue": "Выручка, ₽",
                            "scenario": "Сценарий"
                        },
                        color_discrete_map={
                            "Базовый": "#427CB5",
                            "Оптимистичный": "#299D83",
                            "Пессимистичный": "#D65A63"
                        }
                    ),
                    use_container_width=True
                )

            with st.expander(
                "Сравнение сценариев"
            ):

                show_content(
                    economics.get("scenario_summary")
                )

            with st.expander(
                "Клинико-экономическая оценка"
            ):

                show_content(
                    economics.get(
                        "pharmacoeconomic_results"
                    )
                )

                show_content(
                    economics.get("bia_metrics")
                )

            if dossier.get("ai_analysis_stale"):

                st.info(
                    "Коммерческое заключение ИИ "
                    "требует актуализации."
                )

            else:

                show_content(
                    ai.get("commercial_assessment")
                )

            with st.expander(
                "Источники и допущения"
            ):

                show_content(
                    economics.get("source_notes")
                )

    # ===================================
    # ИСТОЧНИКИ
    # ===================================

    with tabs[6]:

        st.subheader(
            "Доказательная база досье"
        )

        show_content(
            dossier.get("sources")
        )

        with st.expander(
            "Источники анализа когорт"
        ):

            show_content(
                market.get("cohort_sources")
            )

        with st.expander(
            "Источники итогового скоринга"
        ):

            assessment = dossier.get(
                "portfolio_assessment"
            ) or {}

            show_content(
                assessment.get("evidence")
            )

        with st.expander(
            "Ограничения и недостающие данные"
        ):

            show_content(
                ai.get("missing_data")
            )

            show_content(
                market.get("limitations")
            )

    st.divider()

    st.download_button(
        "Скачать полное аналитическое досье",
        json.dumps(
            dossier,
            ensure_ascii=False,
            indent=2,
            default=str
        ).encode("utf-8"),
        file_name=f"{key}_dossier.json",
        mime="application/json",
        key=f"dossier_export_{key}"
    )
