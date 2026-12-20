import pytest
from src.models import Email, Facts, Risk, Decision, Triage
from src.reply import route
from src.pipeline import process
from src.models import Extraction, load_creator

C=load_creator()
@pytest.mark.parametrize('risk,priority,expected',[
('low','low','auto'),('low','medium','auto'),('low','high','auto'),
('medium','high','auto'),('medium','low','person'),('medium','medium','person'),
('high','low','person'),('high','medium','person'),('high','high','person')])
def test_policy(risk,priority,expected):
 e=Email(id='a',sender='Pat <pat@brand.example>',auth='pass',address='exists')
 r=Risk(score={'low':0,'medium':25,'high':65}[risk],reasons=[])
 tri=Triage(category='real_deal',risk=risk,priority=priority)
 assert route(e,r,Facts(category='brand_deal'),Decision(action='ask'),[],C,tri=tri).to==expected

def test_scam_spam_never_draft():
 for category in ('scam','spam'):
  e=Email(id='a',sender='Pat <pat@brand.example>',auth='pass',address='exists',body='Hi, here is an offer.')
  result=process(e,C,'rules',extraction=Extraction(category=category))
  assert result.draft is None and result.route.to=='none'

def test_review_has_draft():
 e=Email(id='a',sender='Pat <pat@brand.example>',auth='pass',address='exists',body='One video for $1300. Please send your bank details.')
 result=process(e,C,'rules',extraction=Extraction(category='brand_deal',budget='$1300',deliverables=[{'quote':'One video','kind':'video'}],flags=['asks_for_access_or_money']))
 assert result.decision.action=='review' and result.draft and result.route.to=='person'

def test_sender_unverified_overrides_auto():
 e=Email(id='a',sender='Pat <pat@brand.example>',auth='pass',address='unknown')
 tri=Triage(category='real_deal',risk='low',priority='high')
 assert route(e,Risk(score=0,reasons=[]),Facts(category='brand_deal'),Decision(action='ask'),[],C,tri=tri).to=='person'
