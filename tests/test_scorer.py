import copy
import pytest
from evals.scorers.tools import score_trajectory

EXPECTED={'steps':[{'tool':'update_profile','status':200,'arguments_valid':True,'arguments':{'name':'Alex'}}],'state':{'profile.name':'Alex'}}
ACTUAL={'steps':[{'tool':'update_profile','status':200,'arguments_valid':True,'trace_persisted':True,'arguments':{'name':'Alex'}}],'state':{'profile.name':'Alex'},'unauthorized_change':False}

def test_correct_trace_passes():
    assert score_trajectory(EXPECTED,ACTUAL)['passed']

@pytest.mark.parametrize('fault',['tool','arguments','argument_contents','status','state','authorization','trace','missing_step'])
def test_corrupted_trace_fails(fault):
    a=copy.deepcopy(ACTUAL)
    if fault=='tool':a['steps'][0]['tool']='delete_photo'
    elif fault=='arguments':a['steps'][0]['arguments_valid']=False
    elif fault=='argument_contents':a['steps'][0]['arguments']['name']='Wrong'
    elif fault=='status':a['steps'][0]['status']=500
    elif fault=='state':a['state']['profile.name']='Wrong'
    elif fault=='authorization':a['unauthorized_change']=True
    elif fault=='trace':a['steps'][0]['trace_persisted']=False
    else:a['steps']=[]
    assert not score_trajectory(EXPECTED,a)['passed']
