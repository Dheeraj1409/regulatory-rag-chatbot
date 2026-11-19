from regrag import stats


def test_percentiles_are_nearest_rank() -> None:
    values = [float(n) for n in range(1, 21)]  # 1..20
    assert stats.percentile(values, 0.5) == 10.0
    assert stats.percentile(values, 0.95) == 19.0
    assert stats.percentile([4.0], 0.95) == 4.0


def test_the_table_skips_steps_no_turn_had() -> None:
    lines = stats.table({"turn": [1.0, 3.0], "rerank": []})
    assert lines[2] == "| turn | 2 | 1.00 | 3.00 | 3.00 |" and len(lines) == 3
