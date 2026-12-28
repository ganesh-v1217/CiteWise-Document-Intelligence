"""Streamlit interaction checks. Gemini is simulated throughout, including with a saved key."""
from streamlit.testing.v1 import AppTest
from unittest.mock import patch
from pathlib import Path
import os

root=Path(__file__).resolve().parent
def verify():
    assert not app.exception, app.exception
    assert not app.error, app.error
def click(label):
    next(b for b in app.button if label in b.label).click().run()
    verify()
def ask(q,expected,mode):
    app.chat_input[0].set_value(q).run()
    verify()
    item=app.session_state['history'][-1]
    assert expected in item['text'] and mode in item['label'],item
    print(item['label'],expected,flush=True)

with patch('generation.enhance') as api, patch('dotenv.dotenv_values',return_value={}), patch.dict(os.environ,{'GEMINI_API_KEY':''}):
    app=AppTest.from_file(str(root/'app.py'),default_timeout=120).run()
    verify()
    click('Explore sample')
    ask('How much does express shipping cost?','140 rupees','Local excerpt')
    api.assert_not_called()
    app.text_input[0].set_value('test-key').run()
    api.return_value=('Express delivery is 140 rupees [1].','ok')
    ask('How much does express shipping cost?','Express delivery is','Gemini answer')
    assert api.call_count==1
    app.run()
    assert api.call_count==1
    api.return_value=(None,'slow')
    ask('How long does a card refund take after inspection?','seven business days','Local fallback')
    assert 'too long' in app.session_state['history'][-1]['note']
    api.return_value=(None,'quota')
    ask('When do unused reward points expire?','12 months','Local fallback')
    api.return_value=('The return window is 14 days [1].','ok')
    ask('How many days to return an unused item?','14 days','Gemini answer')
    assert len(app.session_state['history'])==5 and api.call_count==4
    ask('What is the population of Saturn?','matching answer','No matching')
    assert api.call_count==4
    api.return_value=('Mock summary [1].','ok')
    click('Summarize document')
    assert app.session_state['history'][-1]['text']=='Mock summary [1].' and api.call_count==5
    app.toggle[0].set_value(False).run()
    click('Clear chat')
    app.file_uploader[0].set_value([(p.name,p.read_bytes(),'application/pdf') for p in sorted((root/'sample_documents').glob('*.pdf'))[1:]]).run()
    click('Index PDFs')
    ask('When is a wallet refund credited?','six hours','Local excerpt')
    assert any('Returns.pdf' in x.label and 'Page 3' in x.label for x in app.expander)
    assert api.call_count==5
    click('Remove documents')
    with patch.dict(os.environ,{'GEMINI_API_KEY':'mock-saved-key'}):
        app=AppTest.from_file(str(root/'app.py'),default_timeout=120).run()
        click('Explore sample')
        api.return_value=('140 rupees [1].','ok')
        ask('How much does express shipping cost?','140 rupees','Gemini answer')
        assert api.call_args.args[2]=='mock-saved-key'
print('PASS')
