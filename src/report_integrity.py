"""Refuse to publish or archive a tactical report containing mixed sessions."""

def check_rows(rows, session, section):
    if not isinstance(rows, list):
        raise ValueError(f'FORMAT_RAPPORT_TACTIQUE: {section}')
    names = []
    for row in rows:
        ticker = row.get('ticker')
        if not ticker or row.get('date_seance') != session:
            raise ValueError(f'SEANCE_RAPPORT_TACTIQUE: {section} {ticker}: '
                             f'{row.get("date_seance")} != {session}')
        names.append(ticker)
    if len(set(names)) != len(names):
        raise ValueError(f'DOUBLON_RAPPORT_TACTIQUE: {section}')
    return names


def check_payload(payload, session):
    if not session or payload.get('session') != session:
        raise ValueError('SEANCE_ENVELOPPE_TACTIQUE')
    names = check_rows(payload['top_5_global'], session, 'classement global')
    if names != check_rows(payload['plans'], session, 'dossiers'):
        raise ValueError('CLASSEMENT_DOSSIERS_INCOHERENTS')
    for strategy, groups in payload['top_5_par_strategie'].items():
        conformes=check_rows(groups['conformes'], session, f'{strategy}/conformes')
        surveillance=check_rows(groups['surveillance'], session, f'{strategy}/surveillance')
        if set(conformes) & set(surveillance):
            raise ValueError(f'DOUBLON_RAPPORT_TACTIQUE: {strategy}')


def build_payload(report, valuation, plans, session):
    source = valuation.get('genere_utc')
    if not source or any(x.get('source_v86') != source for x in (report, plans)):
        raise ValueError('GENERATIONS_TACTIQUES_INCOHERENTES')
    payload = {
        'top_5_global': report['top_5_global'],
        'top_5_par_strategie': valuation['top_5_par_strategie'],
        'plans': plans['dossiers'],
        'session': session,
        'achats_autorises': 0,
    }
    check_payload(payload, session)
    return payload
