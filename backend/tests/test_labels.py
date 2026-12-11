from skyalerts.api.labels import describe_key


def test_alert_field_gets_alert_section_and_readable_label():
    d = describe_key("alert.aurora.first_hour")
    assert d.section == "Aurora"
    assert d.label == "First hour to consider"


def test_alert_names_with_underscores_are_humanised():
    assert describe_key("alert.sun_bathing.minimum_score").section == "Sun bathing"
    assert describe_key("alert.sun_bathing.minimum_score").label == "Minimum score to alert"


def test_factor_weight():
    d = describe_key("factor.sun_bathing.cloud_cover.weight")
    assert d.section == "Sun bathing"
    assert d.label == "Cloud cover: weight"


def test_factor_limits():
    assert (
        describe_key("factor.stargazing.cloud_cover.hard_min").label == "Cloud cover: hard minimum"
    )
    assert (
        describe_key("factor.stargazing.cloud_cover.hard_max").label == "Cloud cover: hard maximum"
    )


def test_factor_param():
    d = describe_key("factor.stargazing.cloud_cover.params.zero_at")
    assert d.section == "Stargazing"
    assert d.label == "Cloud cover: zero at"


def test_location_goes_to_general():
    d = describe_key("location")
    assert d.section == "General"
    assert d.label == "Home location"


def test_unknown_key_still_shown_in_other():
    d = describe_key("something.odd")
    assert d.section == "Other"
    assert d.label == "something.odd"


def test_alert_fields_sort_before_factors():
    assert (
        describe_key("alert.aurora.last_hour").order < describe_key("factor.aurora.kp.weight").order
    )


def test_alert_fields_keep_their_natural_order():
    first = describe_key("alert.aurora.minimum_score").order
    second = describe_key("alert.aurora.first_hour").order
    third = describe_key("alert.aurora.last_hour").order
    assert first < second < third


def test_unit_symbols_in_labels():
    assert describe_key("factor.stargazing.cloud_pct.weight").label == "Cloud (%): weight"
