import unittest
import pandas as pd
from market import (closed_candles, freshness, indicators, assessment,
                    candles_from_kraken, candles_from_twelve, parse_forex_catalog, fetch_forex_catalog, CATALOG, market_snapshot, forming_candle, parse_twelve_quote, confluence_votes, historical_check, TRIGGER_BREAKOUT, TRIGGER_CROSS, TRIGGER_REJECTION, trigger_description, strong_confluence, trendline_region, _confluence_checks, confluence_scores, trend_direction, candle_patterns, _evaluate_rules)
from unittest.mock import patch
def base_assessment(d):
    votes,blocked=_confluence_checks(d)
    scores,ready=confluence_scores(votes,blocked)
    value=int(scores.iloc[-1])
    label=("VIÉS DE ALTA" if value>0 else "VIÉS DE BAIXA") if ready.iloc[-1] else "AGUARDAR"
    return label,value,dict(votes.iloc[-1])


class MarketTest(unittest.TestCase):
    def setUp(self):
        self.now=pd.Timestamp("2026-12-17 22:30:00",tz="UTC")
        times=pd.date_range(end=self.now,periods=100,freq="5min")
        p=list(range(100,200))
        self.df=pd.DataFrame(dict(datetime=times,open=p,high=[i+1 for i in p],low=[i-1 for i in p],close=p))
    def test_closed_and_fresh(self):
        closed=closed_candles(self.df,5,self.now)
        self.assertEqual(len(closed),99)
        self.assertTrue(freshness(closed,5,self.now)[0])
        self.assertFalse(freshness(closed,5,self.now+pd.Timedelta(hours=1))[0])
    def test_forming_is_not_promoted_to_history(self):
        observed=self.now+pd.Timedelta(seconds=10)
        snap=market_snapshot(self.df,5,observed)
        self.assertEqual(len(snap["closed"]),99)
        self.assertEqual(len(snap["forming"]),1)
        self.assertEqual(forming_candle(snap["forming"],5,observed,observed).close.iloc[-1],199)
        self.assertIsNone(forming_candle(snap["forming"],5,observed,self.now+pd.Timedelta(minutes=5)))
        self.assertEqual(len(snap["closed"]),99)
    def test_twelve_quote_validation(self):
        observed=self.now+pd.Timedelta(minutes=2)
        payload={"timestamp":int(self.now.timestamp()),"last_quote_at":int((self.now+pd.Timedelta(minutes=1)).timestamp()),"open":"10","high":"12","low":"9","close":"11","is_market_open":True}
        self.assertEqual(parse_twelve_quote(payload,5,observed).close.iloc[-1],11)
        self.assertIsNone(parse_twelve_quote(dict(payload,is_market_open=False),5,observed))
        self.assertIsNone(parse_twelve_quote(dict(payload,low="99"),5,observed))
        self.assertIsNone(parse_twelve_quote(dict(payload,last_quote_at=int((self.now-pd.Timedelta(minutes=1)).timestamp())),5,observed))
        self.assertIsNone(parse_twelve_quote(payload,5,self.now+pd.Timedelta(minutes=5)))
    def test_increasing_and_flat(self):
        self.assertEqual(indicators(self.df)["RSI 14"].iloc[-1],100)
        self.assertEqual(assessment(indicators(self.df))[0],"AGUARDAR") # no fresh breakout/crossover
        flat=self.df.copy()
        for k in ["open","high","low","close"]: flat[k]=5
        self.assertEqual(assessment(indicators(flat))[0],"AGUARDAR")
    def setup_rule_candles(self):
        return pd.DataFrame(dict(open=[100.0]*40,close=[100.8]*40,
            high=[102.0]*39+[101.0],low=[98.0]*39+[99.9],
            **{"EMA 9":[98.0]*40,"EMA 21":[97.0]*40,
               "RSI 14":[60]*40,"MACD":[1.0]*40,"Sinal MACD":[0.0]*40}))
    def test_background_alignment_needs_trigger(self):
        d=self.setup_rule_candles()
        label,score,votes=base_assessment(d)
        self.assertEqual((label,score),("AGUARDAR",4))
        self.assertEqual(votes[TRIGGER_BREAKOUT],0)
        self.assertEqual(votes[TRIGGER_CROSS],0)
    def test_breakout_uses_close_not_wick_and_prior_levels(self):
        d=self.setup_rule_candles()
        d.loc[39,["high","close"]]=[103.4,102.0]
        self.assertEqual(base_assessment(d)[0],"AGUARDAR") # touch, not a break
        d.loc[39,"close"]=103.0
        label,score,votes=base_assessment(d)
        self.assertEqual((label,score),("VIÉS DE ALTA",5))
        self.assertEqual(votes[TRIGGER_BREAKOUT],1)
        self.assertEqual(votes[TRIGGER_CROSS],0)
        self.assertEqual(trigger_description(votes,"CALL"),"Rompimento de resistência")
        # Future data cannot change earlier votes.
        future=pd.concat([d,d.tail(1).assign(high=200)],ignore_index=True)
        self.assertTrue(confluence_votes(future).iloc[:40].equals(confluence_votes(d)))
    def test_crossover_without_breakout_and_insufficient_checks(self):
        d=self.setup_rule_candles()
        d.loc[38,"EMA 9"]=96.0
        label,score,votes=base_assessment(d)
        self.assertEqual((label,score),("VIÉS DE ALTA",5))
        self.assertEqual(votes[TRIGGER_BREAKOUT],0)
        self.assertEqual(votes[TRIGGER_CROSS],1)
        d.loc[39,"RSI 14"]=50
        self.assertEqual(base_assessment(d)[:2],("VIÉS DE ALTA",4))
        self.assertEqual(trigger_description(votes,"CALL"),"Cruzamento de alta EMA 9/21")
        d.loc[39,"MACD"]=0.0
        self.assertEqual(base_assessment(d)[:2],("AGUARDAR",3))
    def test_bearish_breakout_and_cross(self):
        d=self.setup_rule_candles()
        d[["EMA 9","EMA 21","RSI 14","MACD","Sinal MACD"]]=[101.0,102.0,40,-1.0,0.0]
        d.loc[39,["close","low","high"]]=[97.0,96.8,100.2]
        label,score,votes=base_assessment(d)
        self.assertEqual((label,score),("VIÉS DE BAIXA",-5))
        self.assertEqual(votes[TRIGGER_BREAKOUT],-1)
        d.loc[39,["close","low","high"]]=[99.2,99.0,100.1]
        d.loc[38,"EMA 9"]=103.0
        label,score,votes=base_assessment(d)
        self.assertEqual((label,score),("VIÉS DE BAIXA",-5))
        self.assertEqual(votes[TRIGGER_CROSS],-1)
        self.assertEqual(votes[TRIGGER_BREAKOUT],0)
    def test_breakout_alone_and_strong_combination(self):
        d=self.setup_rule_candles()
        d.loc[39,["high","close","RSI 14","MACD"]]=[103.4,103.0,50,0.0]
        label,score,votes=base_assessment(d)
        self.assertEqual((label,score),("VIÉS DE ALTA",3))
        self.assertFalse(strong_confluence(votes,"CALL"))
        d.loc[38,"EMA 9"]=96
        label,score,votes=base_assessment(d)
        self.assertEqual((label,score),("VIÉS DE ALTA",4))
        self.assertTrue(strong_confluence(votes,"CALL"))
    def test_support_resistance_rejection_and_invalid_touch(self):
        d=self.setup_rule_candles()
        d.loc[39,["open","close","low","high","RSI 14","MACD"]]=[99.6,100.5,98.1,100.8,50,0.0]
        label,score,votes=base_assessment(d)
        self.assertEqual(label,"VIÉS DE ALTA")
        self.assertEqual(votes[TRIGGER_REJECTION],1)
        self.assertEqual(votes[TRIGGER_BREAKOUT],0)
        self.assertEqual(trigger_description(votes,"CALL"),"Toque e rejeição do suporte")
        d.loc[39,["open","close","low","high"]]=[100.6,99.6,99.3,102.0]
        label,score,votes=base_assessment(d)
        self.assertEqual(label,"VIÉS DE BAIXA")
        self.assertEqual(votes[TRIGGER_REJECTION],-1)
        self.assertEqual(trigger_description(votes,"PUT"),"Toque e rejeição da resistência")
        # A touch without a substantial rejection wick does not qualify.
        d.loc[39,["open","close","low","high"]]=[101.9,100.1,99.3,102.0]
        self.assertEqual(base_assessment(d)[0],"AGUARDAR")
        # Rejecting both extremes in the same wide candle is ambiguous.
        d.loc[39,["open","close","low","high"]]=[100.6,99.6,98.0,102.0]
        self.assertEqual(base_assessment(d)[0],"AGUARDAR")
    def trendline_breakout_fixture(self):
        d=pd.DataFrame({"open":[103.0]*40,"close":[104.0]*40,
            "high":[104.0]*40,"low":[101.6]*40,
            "EMA 9":[101.0]*40,"EMA 21":[100.0]*40,
            "RSI 14":[60.0]*40,"MACD":[1.0]*40,"Sinal MACD":[0.0]*40})
        d.loc[10,"low"]=95.0
        d.loc[25,"low"]=99.0
        d.loc[39,["open","close","low","high"]]=[103.2,105.0,102.6,105.5]
        return d
    def test_breakout_near_lta_blocked_even_with_crossover(self):
        d=self.trendline_breakout_fixture()
        d.loc[38,"EMA 9"]=99.0
        checks,blocked=_confluence_checks(d)
        self.assertTrue(blocked.iloc[-1])
        self.assertEqual(checks[TRIGGER_BREAKOUT].iloc[-1],0)
        self.assertEqual(checks[TRIGGER_CROSS].iloc[-1],1)
        self.assertEqual(base_assessment(d)[0],"AGUARDAR")
        self.assertFalse(strong_confluence(base_assessment(d)[2],"CALL"))
    def test_breakout_near_ltb_blocked(self):
        d=self.trendline_breakout_fixture()
        transformed=d.copy()
        transformed["open"]=200-d.open
        transformed["close"]=200-d.close
        transformed["high"]=200-d.low
        transformed["low"]=200-d.high
        transformed["EMA 9"]=200-d["EMA 9"]
        transformed["EMA 21"]=200-d["EMA 21"]
        transformed["RSI 14"]=100-d["RSI 14"]
        transformed["MACD"]=-d["MACD"]
        checks,blocked=_confluence_checks(transformed)
        self.assertTrue(blocked.iloc[-1])
        self.assertEqual(checks[TRIGGER_BREAKOUT].iloc[-1],0)
        self.assertEqual(base_assessment(transformed)[0],"AGUARDAR")
    def test_breakout_away_from_trendline_remains_eligible(self):
        d=self.trendline_breakout_fixture()
        d.loc[39,["open","low"]]=[104.0,103.6]
        checks,blocked=_confluence_checks(d)
        self.assertFalse(blocked.iloc[-1])
        self.assertEqual(checks[TRIGGER_BREAKOUT].iloc[-1],1)
        self.assertEqual(base_assessment(d)[0],"VIÉS DE ALTA")
    def test_prior_breach_invalidates_trendline_and_future_does_not_change_filter(self):
        d=self.trendline_breakout_fixture()
        original,blocked=_confluence_checks(d)
        future=pd.concat([d,d.tail(1).assign(high=200),d.tail(1).assign(low=1)],ignore_index=True)
        new,new_blocked=_confluence_checks(future)
        self.assertTrue(original.equals(new.iloc[:len(d)]))
        self.assertTrue(blocked.equals(new_blocked.iloc[:len(d)]))
        d.loc[38,["close","low"]]=[100.0,99.5]
        self.assertFalse(_confluence_checks(d)[1].iloc[-1])
        self.assertEqual(base_assessment(d)[0],"VIÉS DE ALTA")
    def test_historical_filter_matches_live_filter(self):
        tail=self.trendline_breakout_fixture()
        d=pd.concat([pd.concat([tail.iloc[:1]]*20,ignore_index=True),tail],ignore_index=True)
        d["EMA 50"]=[94+i*.05 for i in range(len(d))]
        d.loc[59,["open","close","low","high"]]=[103.2,108.0,102.6,108.1]
        following=d.tail(1).assign(open=108.0,close=108.5,high=109.0,low=107.9)
        self.assertEqual(assessment(d)[0],"AGUARDAR")
        self.assertEqual(historical_check(pd.concat([d,following],ignore_index=True)),(0,0))
        d.loc[59,["open","low"]]=[104.0,103.8]
        self.assertEqual(assessment(d)[0],"VIÉS DE ALTA")
        self.assertEqual(historical_check(pd.concat([d,following],ignore_index=True)),(1,1))
    def test_no_trendline_from_unconfirmed_pivot(self):
        d=self.trendline_breakout_fixture()
        # The second swing has only two right-hand bars before the candidate.
        d.loc[25,"low"]=101.6
        d.loc[36,"low"]=99.0
        self.assertFalse(_confluence_checks(d)[1].iloc[-1])
        self.assertEqual(base_assessment(d)[0],"VIÉS DE ALTA")
    def test_conflicting_triggers_are_blocked(self):
        d=self.setup_rule_candles()
        d.loc[39,["close","low","high"]]=[97.0,96.8,100.1]
        d.loc[38,"EMA 9"]=96.0
        label,score,votes=base_assessment(d)
        self.assertEqual((label,score),("AGUARDAR",0))
        self.assertEqual(votes[TRIGGER_BREAKOUT],-1)
        self.assertEqual(votes[TRIGGER_CROSS],1)
    def confirmed_breakout_fixture(self):
        # Use actual EMA calculations from a rising market with 70 closed bars.
        p=[float(x) for x in range(100,170)]
        raw=pd.DataFrame({"open":p,"close":[x+.8 for x in p],
            "high":[x+.85 for x in p],"low":[x-.1 for x in p]})
        return indicators(raw)
    def test_full_rule_bullish_and_bearish(self):
        d=self.confirmed_breakout_fixture()
        label,score,votes,detail=assessment(d,with_confirmation=True)
        self.assertEqual(label,"VIÉS DE ALTA")
        self.assertEqual(detail,{"Tendência":"Alta","Padrão de candle":"Vela de impulso de alta"})
        raw=pd.DataFrame({"open":400-d.open,"close":400-d.close,"high":400-d.low,"low":400-d.high})
        label,score,votes,detail=assessment(indicators(raw),with_confirmation=True)
        self.assertEqual(label,"VIÉS DE BAIXA")
        self.assertEqual(detail,{"Tendência":"Baixa","Padrão de candle":"Vela de impulso de baixa"})
    def test_countertrend_and_flat_trend_are_blocked(self):
        d=self.confirmed_breakout_fixture()
        # Real bullish breakout shape, but broad trend is manually set bearish.
        d["EMA 50"]=[200-i*.1 for i in range(len(d))]
        d["EMA 21"]=150
        self.assertEqual(base_assessment(d)[0],"VIÉS DE ALTA")
        self.assertEqual(trend_direction(d).iloc[-1],-1)
        self.assertEqual(assessment(d)[0],"AGUARDAR")
        d["EMA 50"]=150.0
        self.assertEqual(trend_direction(d).iloc[-1],0)
        self.assertEqual(assessment(d)[0],"AGUARDAR")
    def test_breakout_without_pattern_or_warmup_is_blocked(self):
        d=self.confirmed_breakout_fixture()
        # Breakout still closes above previous high, but has a tiny body
        # and long wicks on both sides (no directional pattern).
        d.loc[69,["open","close","high","low"]]=[169.7,169.8,170.8,168.7]
        self.assertEqual(base_assessment(d)[0],"VIÉS DE ALTA")
        self.assertEqual(trend_direction(d).iloc[-1],1)
        self.assertEqual(candle_patterns(d)["direction"].iloc[-1],0)
        self.assertEqual(assessment(d)[0],"AGUARDAR")
        short=self.confirmed_breakout_fixture().iloc[:53]
        self.assertEqual(assessment(short)[0],"AGUARDAR")
    def test_pattern_against_trend_blocks_breakout(self):
        d=self.confirmed_breakout_fixture()
        # The candle breaks a horizontal high but rejects the price higher up.
        d.loc[69,["open","close","high","low"]]=[170.0,169.5,171.5,169.4]
        self.assertEqual(base_assessment(d)[0],"VIÉS DE ALTA")
        self.assertEqual(trend_direction(d).iloc[-1],1)
        self.assertEqual(candle_patterns(d)["name"].iloc[-1],"Estrela cadente")
        self.assertEqual(assessment(d)[0],"AGUARDAR")
    def test_crossover_and_support_rejection_can_still_qualify_with_confirmation(self):
        d=self.confirmed_breakout_fixture()
        d.loc[68,"high"]=175.0
        d.loc[68,"EMA 9"]=d.loc[68,"EMA 21"]-1.0
        label,score,votes=assessment(d)
        self.assertEqual(label,"VIÉS DE ALTA")
        self.assertEqual(votes[TRIGGER_BREAKOUT],0)
        self.assertEqual(votes[TRIGGER_CROSS],1)
        tail=self.setup_rule_candles()
        d=pd.concat([pd.concat([tail.iloc[:1]]*20,ignore_index=True),tail],ignore_index=True)
        d["EMA 50"]=[90+i*.05 for i in range(len(d))]
        d.loc[59,["open","close","low","high"]]=[99.6,100.3,98.1,100.6]
        label,score,votes,detail=assessment(d,with_confirmation=True)
        self.assertEqual(label,"VIÉS DE ALTA")
        self.assertEqual(votes[TRIGGER_REJECTION],1)
        self.assertEqual(detail["Padrão de candle"],"Martelo")
    def test_patterns_engulf_pin_and_three_candles(self):
        def patterns(rows):
            return candle_patterns(pd.DataFrame(rows,columns=["open","high","low","close"]))
        engulf=patterns([(103,103.2,100.8,101),(100.9,103.4,100.8,103.2)])
        self.assertEqual((engulf.direction.iloc[-1],engulf.name.iloc[-1]),(1,"Engolfo de alta"))
        pin=patterns([(100,100.55,98.4,100.5)])
        self.assertEqual((pin.direction.iloc[-1],pin.name.iloc[-1]),(1,"Martelo"))
        pin_down=patterns([(100,101.6,99.45,99.5)])
        self.assertEqual((pin_down.direction.iloc[-1],pin_down.name.iloc[-1]),(-1,"Estrela cadente"))
        morning=patterns([(110,110.2,103.8,104),(104,105,103,104.1),(104.2,108.6,103.8,108.2)])
        self.assertEqual((morning.direction.iloc[-1],morning.name.iloc[-1]),(1,"Estrela da manhã"))
        evening=patterns([(104,110.2,103.8,110),(110,111,109,109.9),(109.8,110.2,105.4,105.8)])
        self.assertEqual((evening.direction.iloc[-1],evening.name.iloc[-1]),(-1,"Estrela da noite"))
    def test_patterns_and_trend_do_not_look_ahead_and_gap_rejects_engulf(self):
        d=self.confirmed_breakout_fixture()
        original=_evaluate_rules(d)
        extended=pd.concat([d,d.tail(1).assign(close=300,high=301)],ignore_index=True)
        new=_evaluate_rules(extended)
        for a,b in zip(original,new): self.assertTrue(a.equals(b.iloc[:len(d)]))
        pair=pd.DataFrame({"open":[103,100.9],"high":[103.2,104.0],"low":[100.8,100.0],
            "close":[101,103.2],"datetime":pd.to_datetime(["2026-01-01T00:00:00Z","2026-01-01T01:00:00Z"])})
        self.assertEqual(candle_patterns(pair)["name"].iloc[-1],"Engolfo de alta")
        self.assertEqual(candle_patterns(pair,5)["direction"].iloc[-1],0)
    def test_adapters(self):
        td={"values":[{"datetime":"2026-12-17 22:20:00","open":"1","high":"2","low":"0.8","close":"1.2"}]}
        self.assertEqual(len(candles_from_twelve(td)),1)
        kr={"error":[],"result":{"XXBTZUSD":[[1760000000,"1","2","0.8","1.2","1","1",1]],"last":1760000000}}
        self.assertEqual(len(candles_from_kraken(kr)),1)
        with self.assertRaises(ValueError): candles_from_twelve({"status":"error","code":429})
    def test_forex_catalog_real_symbols_only(self):
        payload = {"data": [
            {"symbol": "USD/BRL", "currency_group": "Exotic", "currency_base": "US Dollar", "currency_quote": "Brazilian Real"},
            {"symbol": "EUR/USD", "currency_group": "Major"},
            {"symbol": "EUR/USD"},
            {"symbol": "USD/XYZ", "currency_group": "Exotic"},
            {"symbol": "bad symbol"}, None,
        ], "status": "ok"}
        parsed = parse_forex_catalog(payload)
        self.assertEqual([p["symbol"] for p in parsed], ["EUR/USD", "USD/BRL", "USD/XYZ"])
        self.assertEqual(parsed[1]["quote"], "Brazilian Real")
        self.assertEqual(parsed[0]["group"], "Major")
        self.assertNotIn("GBP/USD", [p["symbol"] for p in parsed])
        with patch("market.get_json", return_value=payload) as mock:
            self.assertEqual(fetch_forex_catalog("test"), parsed)
            mock.assert_called_once_with("https://api.twelvedata.com/forex_pairs", {"format": "JSON", "apikey": "test"})
        for invalid in ({}, {"status":"error"}, {"data":[]}, {"data":[{"symbol":"INVALID"}]}):
            with self.assertRaises(ValueError):
                parse_forex_catalog(invalid)
        self.assertGreater(len(CATALOG["Forex"]), 50)
        self.assertEqual(len(CATALOG["Forex"]),len(set(CATALOG["Forex"])))

if __name__=="__main__": unittest.main()

