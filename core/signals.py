import pandas as pd
import numpy as np
from core.indicators import (
    add_pcr, compute_oi_change, compute_underlying_vwap, compute_iv_rank
)


# indicators you can use in the rule builder (display name -> column name)
INDICATORS = {
    "PCR (OI)":         "pcr",
    "OI Change %":      "oi_change_pct",
    "Close":            "close",
    "Volume":           "volume",
    "Underlying Price": "underlying",
    "VWAP":             "underlying_vwap",
    "IV Rank":          "iv_rank",
}

OPS = [">", "<", ">=", "<=", "crosses above", "crosses below"]


class Condition:
    def __init__(self, indicator, operator, threshold):
        self.indicator = indicator
        self.operator = operator
        self.threshold = float(threshold)

    def eval(self, df):
        if self.indicator not in df.columns:
            return pd.Series(False, index=df.index)
        col = df[self.indicator]
        op = self.operator
        v = self.threshold
        if op == ">":
            return (col > v).fillna(False)
        elif op == "<":
            return (col < v).fillna(False)
        elif op == ">=":
            return (col >= v).fillna(False)
        elif op == "<=":
            return (col <= v).fillna(False)
        elif op == "crosses above":
            return ((col > v) & (col.shift(1) <= v)).fillna(False)
        elif op == "crosses below":
            return ((col < v) & (col.shift(1) >= v)).fillna(False)
        return pd.Series(False, index=df.index)

    def to_dict(self):
        return {"indicator": self.indicator, "operator": self.operator, "threshold": self.threshold}

    @classmethod
    def from_dict(cls, d):
        return cls(d["indicator"], d["operator"], d["threshold"])

    def __repr__(self):
        return f"{self.indicator} {self.operator} {self.threshold}"


class Rule:
    def __init__(self, conditions, logic="AND"):
        self.conditions = conditions  # list of Condition
        self.logic = logic.upper()

    def eval(self, df):
        if not self.conditions:
            return pd.Series(False, index=df.index)
        masks = [c.eval(df) for c in self.conditions]
        if self.logic == "AND":
            result = masks[0]
            for m in masks[1:]:
                result &= m
        else:
            result = masks[0]
            for m in masks[1:]:
                result |= m
        return result

    def to_dict(self):
        return {"conditions": [c.to_dict() for c in self.conditions], "logic": self.logic}

    @classmethod
    def from_dict(cls, d):
        return cls([Condition.from_dict(c) for c in d.get("conditions", [])], d.get("logic", "AND"))


def enrich(df):
    # run all indicators and attach them to df
    # it's okay if some fail — just skip them
    df = df.copy()

    try:
        df = add_pcr(df, method="oi")
    except Exception:
        pass

    try:
        df = compute_oi_change(df)
    except Exception:
        pass

    freq = df.attrs.get("freq", "daily")
    if freq == "intraday":
        try:
            df = compute_underlying_vwap(df)
        except Exception:
            pass

    if "iv" in df.columns:
        try:
            df = compute_iv_rank(df)
        except Exception:
            pass

    return df


def apply_signals(df, entry_rule, exit_rule):
    df = df.copy()
    df["entry"] = entry_rule.eval(df)
    df["exit_sig"] = exit_rule.eval(df)
    return df
