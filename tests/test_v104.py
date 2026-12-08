import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import export_reports
import market_data
import pandas as pd
import report_integrity
import v103_support

SESSION = '2026-12-04'


def row(ticker='AAA.PA', session=SESSION):
    return {'ticker': ticker, 'date_seance': session, 'achat_autorise': False}


class Integrity(unittest.TestCase):
    def setUp(self):
        self.report = {'source_v86': 'latest', 'top_5_global': [row()]}
        self.valuation = {'genere_utc': 'latest', 'top_5_par_strategie': {
            'cassure': {'conformes': [row()], 'surveillance': [row('BBB.PA')], 'nb_conformes_total': 1}}}
        self.plans = {'source_v86': 'latest', 'dossiers': [row()]}

    def payload(self):
        return report_integrity.build_payload(self.report, self.valuation, self.plans, SESSION)

    def test_consistent_payload(self):
        self.assertEqual(self.payload()['achats_autorises'], 0)

    def test_stale_plan_refused_even_when_outer_session_is_current(self):
        self.plans['dossiers'][0]['date_seance'] = '2026-12-02'
        with self.assertRaisesRegex(ValueError, 'SEANCE_RAPPORT_TACTIQUE'):
            self.payload()

    def test_stale_rank_in_any_strategy_refused(self):
        self.valuation['top_5_par_strategie']['cassure']['surveillance'][0]['date_seance'] = '2026-12-02'
        with self.assertRaisesRegex(ValueError, 'SEANCE_RAPPORT_TACTIQUE'):
            self.payload()

    def test_stale_generation_and_mismatched_names_refused(self):
        self.report['source_v86'] = 'old'
        with self.assertRaisesRegex(ValueError, 'GENERATIONS_TACTIQUES_INCOHERENTES'):
            self.payload()
        self.report['source_v86'] = 'latest'
        self.plans['dossiers'][0]['ticker'] = 'BBB.PA'
        with self.assertRaisesRegex(ValueError, 'CLASSEMENT_DOSSIERS_INCOHERENTS'):
            self.payload()

    def test_public_export_keeps_old_files_on_invalid_tactics(self):
        payload = self.payload()
        with tempfile.TemporaryDirectory() as td:
            d = Path(td); r = d/'reports'; r.mkdir()
            for name in ('status', 'tactical', 'patrimonial', 'market', 'backtest'):
                (r/f'{name}.json').write_text('prior publication')
            def put(name, data):
                (d/name).write_text(json.dumps(data))
            put('status.json', {'status':'SUCCESS','session':SESSION,'offline_replay':False})
            put('rapport_patrimonial.json', {'session':SESSION,'offline_replay':False})
            bad = copy.deepcopy(payload)
            bad['plans'][0]['date_seance'] = '2026-12-02'
            put('rapport_tactique.json', {**bad, 'offline_replay':False})
            with patch.object(export_reports,'D',d), patch.object(export_reports,'R',r):
                with self.assertRaisesRegex(ValueError, 'SEANCE_RAPPORT_TACTIQUE'):
                    export_reports.main()
                self.assertTrue(all(p.read_text()=='prior publication' for p in r.glob('*.json')))
                put('rapport_tactique.json', {**payload,'offline_replay':False})
                export_reports.main()
                self.assertEqual(json.loads((r/'tactical.json').read_text())['session'], SESSION)
                put('status.json', {'status':'SUCCESS','session':SESSION,'offline_replay':True})
                with self.assertRaisesRegex(ValueError, 'mode replay'):
                    export_reports.main()

    def test_offline_first_saturday_never_goes_remote(self):
        with tempfile.TemporaryDirectory() as td:
            with patch('market_data.Cache.remote',side_effect=AssertionError('unexpected network')):
                cache = market_data.Cache(None, directory=td, now=pd.Timestamp('2026-12-05T09:00:00+01:00'), offline=True)
                self.assertFalse(cache.monthly_full())
                with self.assertRaisesRegex(ValueError, 'CACHE_HORS_LIGNE_INSUFFISANT'):
                    cache.get('AAA.PA')

    def test_liquidity_is_shared_with_backtests(self):
        rules = v103_support.load('tactical_rules.json')
        self.assertEqual(rules['liquidite_min_eur'], 1_000_000)
        self.assertEqual(v103_support.base_backtest_config()['min_turnover_eur'], rules['liquidite_min_eur'])
        self.assertEqual(v103_support.portfolio_config()['min_turnover_eur'], rules['liquidite_min_eur'])
        self.assertEqual(v103_support.risk_config()['liquidite_min_eur'], rules['liquidite_min_eur'])


if __name__ == '__main__':
    unittest.main()
