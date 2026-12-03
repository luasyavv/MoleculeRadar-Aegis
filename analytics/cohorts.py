"""Sequential conditional patient funnel; no clinical assumptions by default."""
from pathlib import Path
import math
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / 'data' / 'expert' / 'epidemiology.csv'

def load_epidemiology():
    return pd.read_csv(DATA, encoding='utf-8-sig', keep_default_na=False)

def calculate_cohort(population, stages):
    population = float(population)
    if not math.isfinite(population) or population < 0:
        raise ValueError('Некорректная исходная популяция')
    rows = [{'stage': 'Исходная популяция', 'fraction': 1.0, 'patients': population}]
    current = population
    for name, fraction in stages:
        if fraction is None or current is None:
            current = None
        else:
            fraction = float(fraction)
            if not math.isfinite(fraction) or not 0 <= fraction <= 1:
                raise ValueError(f'Некорректная доля: {name}')
            current *= fraction
        rows.append({'stage': name, 'fraction': fraction, 'patients': current})
    return pd.DataFrame(rows)

def cagr(first, last, years):
    if not all(math.isfinite(x) for x in (first,last,years)) or first <= 0 or last < 0 or years <= 0:
        return None
    return (last / first) ** (1 / years) - 1

if __name__ == '__main__':
    df = calculate_cohort(10000, [('Пригодный тест', .7), ('Нужный вариант', .12), ('Клинические критерии', .6), ('Доступ', .8)])
    assert math.isclose(df.iloc[-1]['patients'], 403.2)
    assert pd.isna(calculate_cohort(100, [('Неизвестно', None), ('Доступ', .8)]).iloc[-1]['patients'])
    print(df.to_string(index=False))
    print('OK; epidemiology rows:', len(load_epidemiology()))
