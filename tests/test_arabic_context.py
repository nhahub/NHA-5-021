"""Checks the opt-in pilot cannot splice citations across passage boundaries."""
import unittest
from unittest.mock import Mock, patch
import numpy as np
from AI.rag.multilingual import EvidenceIndex


class ContextPilotTests(unittest.TestCase):
    def test_neighbors_are_bounded_contiguous_and_attributed(self):
        index = EvidenceIndex.__new__(EvidenceIndex)
        index.passages = [dict(passage_id=str(i), document_id='doc', title='Test', locator='p1',
                               source_url='https://example.org', required_notice='fixture',
                               institution='Example', license_url='https://example.org/license', text=text)
                          for i,text in enumerate(['Outside', 'First middle last', 'Other'])]
        index.windows = [dict(passage=p,text=t) for p,t in
                         [(0,'Outside'),(1,'First'),(1,'middle'),(1,'last'),(2,'Other')]]
        index.vectors = np.eye(5,dtype='float32')
        index.encoder = Mock()
        index.encoder.encode.return_value = np.array([[0.,0.,1.,0.,0.]])
        self.assertEqual(index.adjacent_quote(2,1),'middle')
        self.assertEqual(index.adjacent_quote(1),'First middle')
        self.assertEqual(index.adjacent_quote(3),'middle last')
        self.assertEqual(index.contextual_evidence('إيه؟',0),[])
        first = index.contextual_evidence('إيه؟',1)[0]
        self.assertEqual(index.encoder.encode.call_count,2)
        self.assertEqual(first['quote'],'First middle last')
        self.assertEqual(first['passage_id'],'1')
        self.assertEqual(first['institution'],'Example')
        self.assertEqual(index.evidence('إيه؟',1)[0]['quote'],'middle')
        index.windows[3]['text'] = 'foreign'
        self.assertEqual(index.adjacent_quote(2),'middle')

    def test_opt_in_only_and_no_live_source_override(self):
        from AI import guide
        payload = dict(question='ما هو العبور؟', language='ar')
        with patch.dict('os.environ', NVIP_MULTILINGUAL_INDEX='fixture', NVIP_ARABIC_RETRIEVAL_PILOT='0',
                        NVIP_ARABIC_CONTEXT_PILOT='1'), patch('AI.rag.multilingual.get_index') as factory, \
                patch('AI.guide.feed.evidence',return_value=[]) as feed:
            guide.evidence(payload)
            factory.return_value.contextual_evidence.assert_called_once_with(payload['question'])
            feed.return_value = [{'passage_id':'new'}]
            self.assertEqual(guide.evidence(payload),feed.return_value)
            factory.return_value.contextual_evidence.assert_called_once()
