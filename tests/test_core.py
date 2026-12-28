import unittest, subprocess, json
from unittest.mock import patch,MagicMock
from search import Collection,get_encoder,samples,read_pages,UNKNOWN
from generation import enhance,worker
from io import StringIO

class TestLocal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib=Collection(samples(),get_encoder())

    def test_consecutive(self):
        questions=[('How much does express shipping cost?', '140 rupees'),
                   ('How long does a card refund take after inspection?', 'seven business days'),
                   ('When do unused reward points expire?', '12 months')]
        for _ in range(4):
            for q,phrase in questions:
                answer,parts=self.lib.ask(q)
                self.assertIn(phrase,answer)
                self.assertIn(phrase,parts[0].text)

    def test_combined(self):
        text,parts=self.lib.ask('What is the minimum purchase for free shipping and how many reward points can I redeem at minimum?')
        self.assertIn('800',text)
        self.assertIn('200',text)
        self.assertEqual(len({p.file for p in parts[:2]}),2)

    def test_unknown(self):
        self.assertEqual(self.lib.ask('What is the population of Saturn?')[0],UNKNOWN)

    def test_bad_files(self):
        for bad in [[],samples()*2,[('bad.pdf',b'')]]:
            with self.assertRaises(ValueError):
                read_pages(bad)

    def test_keyword_fallback(self):
        broken=MagicMock()
        broken.encode.side_effect=ValueError()
        lib=Collection(samples(),broken)
        self.assertEqual(lib.mode,'Keyword search')
        self.assertIn('140 rupees',lib.ask('How much does express shipping cost?')[0])

    def test_local_highlights(self):
        text,parts=self.lib.highlights('Returns.pdf')
        self.assertEqual(len(parts),4)
        self.assertTrue(all(p.file=='Returns.pdf' for p in parts))

    @patch('generation.subprocess.run')
    def test_timeout_then_local(self,run):
        run.side_effect=subprocess.TimeoutExpired('test',15)
        text,parts=self.lib.ask('How much is express shipping?')
        self.assertEqual(enhance('cost',parts,'fake','mock'),(None,'slow'))
        self.assertIn('seven business days',self.lib.ask('How long does a card refund take?')[0])

    @patch('generation.subprocess.run')
    def test_invalid_citations(self,run):
        for reply in ['Unsupported answer','Wrong [99]','Not valid [0]','UNKNOWN']:
            run.return_value.stdout=json.dumps(dict(text=reply))
            self.assertIsNone(enhance('cost',self.lib.pages,'fake','mock')[0])
        run.return_value.stdout=json.dumps(dict(text='A valid citation [1].'))
        self.assertIsNotNone(enhance('cost',self.lib.pages,'fake','mock')[0])

    def invoke(self, model='gemini-3.1-flash-lite'):
        data=dict(key='fake',question='query',model=model,passages=['test'])
        with patch('sys.stdin',StringIO(json.dumps(data))):
            return worker()

    @patch('generation.build_opener')
    def test_failures(self,opener):
        send=opener.return_value.open
        for code,reason in [(429,'quota'),(403,'access'),(404,'model'),(503,'offline')]:
            exc=Exception('simulated')
            exc.code=code
            send.side_effect=exc
            self.assertEqual(self.invoke(),dict(reason=reason))
        send.side_effect=TimeoutError()
        self.assertEqual(self.invoke(),dict(reason='slow'))
        self.assertEqual(send.call_count,5)

    @patch('generation.build_opener')
    def test_response_and_request(self,opener):
        send=opener.return_value.open
        self.assertEqual(self.invoke('../bad'),{'reason':'model'})
        send.assert_not_called()
        parts=[{'thought':True,'text':'skip'},{'text':'Response [1]'}]
        reply=json.dumps({'candidates':[{'content':{'parts':parts}}]})
        send.return_value.__enter__.return_value.read.side_effect=['bad',reply]
        self.assertEqual(self.invoke(),{'reason':'offline'})
        self.assertEqual(self.invoke(),{'text':'Response [1]'})
        req=send.call_args.args[0]
        self.assertNotIn('fake',req.full_url)
        self.assertEqual(req.get_header('X-goog-api-key'),'fake')
        body=json.loads(req.data)
        self.assertEqual(json.loads(body['contents'][0]['parts'][0]['text'])['evidence'],
                         [{'id':1,'text':'test'}])

    def test_real_subprocess_bad_model(self):
        self.assertEqual(enhance('query',self.lib.pages,'fake','../bad'),(None,'model'))
