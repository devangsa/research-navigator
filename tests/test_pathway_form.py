from pathlib import Path
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / 'pathway_form.py'


def test_form_returns_complete_pathway_without_chat():
    app = AppTest.from_file(str(APP)).run(timeout=20)
    assert not app.exception
    app.selectbox[0].select('Reviewed training example (synthetic)')
    app.button[0].click().run(timeout=20)
    assert not app.exception
    request, blueprint, dataset, _ = app.session_state['pathway_result']
    assert request.raw_problem_text == app.text_area[0].value
    assert blueprint.complete
    assert blueprint.access_portal_handoff['eligible_node_ids'] == ['embl', 'sweden']
    assert len(app.get('chat_input')) == 0
    assert len(app.get('download_button')) == 2


def test_new_question_replaces_result_and_shows_gaps():
    app = AppTest.from_file(str(APP)).run(timeout=20)
    app.selectbox[0].select('Reviewed training example (synthetic)')
    app.button[0].click().run(timeout=20)
    app.text_area[0].set_value('Image live zebrafish embryos under BSL-2.')
    app.button[0].click().run(timeout=20)
    assert not app.exception
    _, blueprint, _, _ = app.session_state['pathway_result']
    assert not blueprint.complete
    assert {gap.field_name for gap in blueprint.missing_gaps} == {'biosafety_level'}
    assert blueprint.access_portal_handoff is None
    assert len(app.get('download_button')) == 1


def test_blank_question_clears_previous_result():
    app = AppTest.from_file(str(APP)).run(timeout=20)
    app.selectbox[0].select('Reviewed training example (synthetic)')
    app.button[0].click().run(timeout=20)
    app.text_area[0].set_value(' ')
    app.button[0].click().run(timeout=20)
    assert not app.exception
    assert app.error
    assert 'pathway_result' not in app.session_state
