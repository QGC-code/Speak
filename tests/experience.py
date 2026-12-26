"""Exercise the actual chat router, durable transitions and evidence policy with fictional data."""
import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kaikou.scripts import learning, experience as x

DAY = '2026-03-01'
OLD = {'v': 3, 'chunks': [1], 'immersion_v2': {'cursor': {'stage':'EXPLAIN','topic':'Old'},
       'items': {'old': {'level':'S3','due':'2026-02-14'}}, 'events': [{'untouched':1}],
       'daily_memory': {'outbox': {'pending':7}}, 'extra': 'preserved'}}

def move(doc, op, day=DAY, **kw):
    rev = x.state(doc)['revision']
    return x.apply(doc, dict(op=op,id='ev-'+str(rev),day=day,revision=rev,**kw))

def play(doc=OLD,mode='quick',series='band',day=DAY):
    return move(doc,'start',day,mode=mode,series=series)

def answer(doc, day=DAY, raw='I can bring a spare cable.'):
    return move(doc,'answer',day,question=x.view(doc)['id'],raw=raw)

def review(doc, day=DAY, **kw):
    details = dict(result='success',reply="Good, we'll use yours.",focus='proposal',outcome='correct',
                   context='rehearsal',skill='negotiate',help='unknown')
    return move(doc,'judge',day,**(details | kw))

class Experience(unittest.TestCase):
    def test_router(self):
        for cmd, mode in [('开口30秒','quick'),('摸鱼一下','break'),('开口，继续剧情','story'),
                          ('开口·乐队','story'),('开口随机惊喜','surprise'),('开口周报','report'),
                          ('今天练三分钟英语','break'),('开口每周挑战','weekly')]:
            self.assertEqual(x.intent(cmd),mode)
            self.assertEqual(learning.route(cmd),'english')
        for cmd in ('设计开口7.0','翻译“开口30秒”','查询租房价格','我想组乐队','继续','开口'):
            self.assertIsNone(x.intent(cmd))
        for stage in ['OUTPUT','RETEST','DIALOGUE_WAITING','待反馈','迁移待答','EXTRA_FEEDBACK','DIALOGUE_EVALUATE']:
            self.assertEqual(x.route('开口30秒',stage),'resume')
        self.assertEqual(x.route('开口周报','待反馈'),'report')
        self.assertEqual(x.route('开口30秒','EXPLAIN'),'quick')
        self.assertEqual(x.route('开口','EXPLAIN'),'resume')
        self.assertEqual(x.route('开口','COMPLETE'),'welcome')
        self.assertEqual(x.route('开口，继续剧情','EXPLAIN',exam=True),'exam')
        self.assertEqual(x.route('开口30秒','OUTPUT',park=True),'quick')

    def test_preserve(self):
        before=deepcopy(OLD)
        d=play()
        self.assertEqual(OLD,before)
        self.assertEqual(set(x.view(d)),{'id','scene','role','goal','prompt'})
        self.assertEqual(x.view(d),x.view(json.loads(json.dumps(d))))
        self.assertEqual(x.view(answer(d))['status'],'pending_feedback')
        d=review(answer(d))
        self.assertEqual(x.view(d)['status'],'done')
        self.assertNotIn('upgrade',x.view(d))
        self.assertEqual(x.state(d)['revision'],3)
        self.assertNotIn('level',d['immersion_v2']['items']['proposal'])
        self.assertEqual(x.state(d)['runs'][0]['turns'][0]['raw'],'I can bring a spare cable.')
        self.assertEqual(x.state(d)['stories'],{})
        event=d['immersion_v2']['events'].pop()
        self.assertEqual(event['event_id'],d['immersion_v2']['items']['proposal']['evidence_ids'][0])
        self.assertEqual(event['learner_excerpt'],'I can bring a spare cable.')
        del d['immersion_v2']['experience7'],d['immersion_v2']['items']['proposal']
        self.assertEqual(d,before)
        self.assertEqual(OLD,before)

    def test_launch_from_chat(self):
        self.assertEqual(x.launch(OLD,'开口',DAY)['action'],'resume')
        e=x.launch(OLD,'开口·乐队',DAY)
        d=x.apply(OLD,e['event'])
        self.assertEqual(x.view(d)['scene'],'地下乐队')
        self.assertEqual(x.launch(d,'继续剧情',DAY)['action'],'resume_side')
        d=review(answer(d),memory='We played unplugged.')
        e=x.launch(d,'继续剧情','2026-03-02')
        self.assertIn('We played unplugged.',x.view(x.apply(d,e['event']))['prompt'])
        self.assertEqual(x.launch(d,'开口周报',DAY)['report']['answers'],1)
        self.assertEqual(x.launch(d,'分析开口产品',DAY)['action'],'unrelated')
        d['immersion_v2']['cursor']['exam_active']=True
        self.assertEqual(x.launch(d,'开口30秒',DAY)['action'],'exam')
        self.assertEqual(x.launch(OLD,'继续剧情',DAY)['action'],'choose_story')

    def test_rehearsal_is_not_delayed(self):
        d=OLD
        for dt,ctx,help_type in [(DAY,'work','verified_none'),('2026-03-07','travel','guided'),
                                 ('2026-03-08','band','verified_none')]:
            d=review(answer(play(d,day=dt),dt),dt,context=ctx,help=help_type,verification='controlled')
        self.assertEqual(x.report(d,'2026-03-08')['transfer'],[0,0])
        self.assertNotEqual(d['immersion_v2']['items']['proposal']['level'],'S6')

    def test_requested_topic_overrides_rotation(self):
        for phrase in ('今天只想开口30秒，主题是住酒店','开口30秒，练酒店入住','开口30秒，主题是天文台'):
            d=x.launch(OLD,phrase,DAY)
            self.assertEqual(d['action'],'custom')
            self.assertNotIn('event',d)
            custom=dict(title='Hotel',role='Reception',goal='保留房间',prompt='What time will you arrive?')
            d=x.launch(OLD,phrase,DAY,custom=custom)
            shot=x.apply(OLD,d['event'])
            self.assertEqual(x.view(shot)['prompt'],custom['prompt'])
            done=review(answer(shot))
            self.assertEqual(x.root(done,0)['fields']['topic'],'Hotel')
            self.assertEqual(x.restore(x.root(done,0)['fields'],[x.studio(done,0)]),x.state(done)['runs'][-1])
        self.assertEqual(x.launch(OLD,'周报',DAY)['action'],'report')
        self.assertIsNone(learning.route('周报'))
        self.assertEqual(x.launch(OLD,'开口30秒，主题是乐队',DAY)['event']['series'],'band')
        self.assertIsNone(x.intent('帮我测试开口30秒，练酒店入住'))
        self.assertEqual(x.launch(OLD,'继续剧情',DAY)['action'],'choose_story')

    def test_idempotence_and_lock(self):
        e=dict(id='once',revision=0,day=DAY,op='start',mode='quick',series='rent')
        d=x.apply(OLD,e)
        self.assertEqual(x.apply(d,e),d)
        for patch in [dict(mode='story'),dict(id='race'),dict(id='2',revision=1)]:
            with self.assertRaises(ValueError):x.apply(d,e|patch)
        with self.assertRaises(ValueError):move(d,'answer',question='unknown',raw='OK')
        for txt in ('   ','继续','暂停','再说一次','给个提示'):
            with self.assertRaises(ValueError):answer(d,raw=txt)
        with self.assertRaises(ValueError):review(d)
        with self.assertRaises(ValueError):move(answer(d),'answer',question=x.view(d)['id'],raw='Again.')
        with self.assertRaises(ValueError):move(answer(d),'cancel')
        locked=deepcopy(OLD)
        locked['immersion_v2']['cursor'].update(stage='OUTPUT',pending_question='Where?')
        with self.assertRaises(ValueError):play(locked)
        self.assertEqual(move(locked,'start',park=True,series='rent',mode='break')['immersion_v2']['cursor'],
                         locked['immersion_v2']['cursor'])

    def test_consequence_and_limits(self):
        for s in x.SCENES:
            d=play(mode='story',series=s)
            first=x.view(d)
            a=answer(d)
            win=review(a,result='success',memory='The deal stands.')
            loss=review(a,result='blocked',reply='No deal.',memory='No deal.')
            self.assertNotEqual(x.view(play(win,'story',s))['prompt'],x.view(play(loss,'story',s))['prompt'])
            self.assertEqual(x.view(play(win,'story',s))['scene'],first['scene'])
            self.assertIn('The deal stands.',x.view(play(win,'story',s))['prompt'])
            self.assertNotEqual(x.view(play(win,'story',s))['prompt'],first['prompt'])
        self.assertGreaterEqual(len(x.SCENES),7)
        for mode,cap in [('break',2),('story',4),('weekly',4)]:
            d=play(mode=mode)
            for _ in range(cap-1):
                d=review(answer(d),result='open',prompt='What happens next?')
            with self.assertRaises(ValueError):review(answer(d),result='open',prompt='One more?')
            self.assertEqual(x.view(review(answer(d)))['status'],'done')
        d=move(play(mode='story'),'cancel')
        self.assertEqual(x.state(d)['stories'],{})
        self.assertEqual(x.report(d,DAY)['answers'],0)

    def test_restore_and_branch(self):
        d=review(answer(play(mode='story')), result='open',reply='We lost the key.',prompt='Now what?')
        self.assertIn('We lost the key.',x.view(d)['prompt'])
        root=x.root(d,0)
        self.assertEqual(root['fields']['kind'],'lesson')
        self.assertEqual(root['id'],x.studio(d,0)['fields']['parentId'])
        self.assertEqual(root['fields']['prompt'],x.view(d)['prompt'])
        self.assertEqual(x.studio(d,2,turn=0)['fields']['stage'],'结课')
        self.assertEqual(x.restore(root['fields'],[x.studio(d,2,turn=0),x.studio(d,0)]),x.state(d)['runs'][-1])
        with self.assertRaises(ValueError):x.restore(root['fields'],[x.studio(d,0)])
        with self.assertRaises(ValueError):x.apply(d,dict(op='answer',day=DAY,id='cross',revision=3,
                                               raw='Sure.',question='ev-0'))
        self.assertNotEqual(x.view(play(review(answer(play(mode='story')),memory='They said yes.'),'story'))['prompt'],
                            x.view(play(mode='story'))['prompt'])

    def test_new_season_and_episode_lock(self):
        d=OLD
        for index in range(3):
            d=review(answer(play(d,'story','band')),memory='The band agreed.')
        req=x.launch(d,'继续剧情',DAY)
        self.assertEqual(req['action'],'new_episode')
        req=x.launch(d,'继续剧情',DAY,episode={'goal':'商定彩排','prompt':'When can we rehearse?'})
        d=x.apply(d,req['event'])
        self.assertIn('When can we rehearse?',x.view(d)['prompt'])
        d['immersion_v2']['cursor']['exam_active']=True
        with self.assertRaises(ValueError):answer(d)

    def test_cap_exposure_and_legacy(self):
        d=move(play(mode='break'),'hint',text='Some help.')
        d=review(answer(d),result='open',prompt='How come?',reply='I see.')
        d=review(answer(d),help='verified_none',verification='controlled')
        self.assertEqual(d['immersion_v2']['items']['proposal']['level'],'S3')
        d=deepcopy(OLD)
        d['immersion_v2']['events'].append({'event_id':'k7-ev-0'})
        with self.assertRaises(ValueError):review(answer(play(d)))
        d=move(OLD,'start',mode='story',series='band',day=DAY)
        d=answer(d,day='2026-03-02')
        self.assertEqual(x.report(d,'2026-03-02')['completed'],0)
        self.assertEqual(x.report(d,'2026-03-02')['answers'],1)

    def test_assistance_and_validation(self):
        h=move(play(),'hint',text='Try saying it more simply.')
        d=review(answer(h),help='verified_none',verification='controlled')
        self.assertEqual(d['immersion_v2']['items']['proposal']['level'],'S3')
        for p in ({'help':'verified_none'}, {'outcome':'bad'}, {'result':'pass'}, {'context':''},
                  {'result':'open','prompt':'Try? Again?'},{'result':'open','prompt':'Again?'}, {'skill':'gossip'}):
            with self.assertRaises(ValueError):review(answer(play()),**p)
        d=review(answer(play()),outcome='synonym')
        self.assertNotIn('proposal',d['immersion_v2']['items'])
        self.assertEqual(x.report(d,DAY)['communicated'],1)
        for help_type in ('unknown','none_reported'):
            d=review(answer(play()),help=help_type)
            self.assertNotIn('level',d['immersion_v2']['items']['proposal'])
        d=review(answer(play()),outcome='failure',result='success')
        self.assertTrue(d['immersion_v2']['items']['proposal']['lapsed'])
        self.assertEqual(x.report(d,DAY)['communicated'],1)

    def test_longitudinal_report(self):
        d=OLD
        for dt,ctx in [(DAY,'rehearsal'),('2026-03-02','rehearsal'),('2026-03-08','work')]:
            # Next day the learner worked on an unrelated target.
            d=review(answer(play(d,day=dt),dt),dt,context=ctx,help='verified_none',verification='controlled',
                     focus='other' if dt=='2026-03-02' else 'proposal')
        self.assertEqual(d['immersion_v2']['items']['proposal']['level'],'S6')
        before=deepcopy(d)
        r=x.report(d,'2026-03-08',since=DAY)
        self.assertEqual(r['d1'],[1,2])
        self.assertEqual(r['d7'],[1,1])
        self.assertEqual(r['transfer'],[1,1])
        self.assertEqual(r['answers'],3)
        self.assertEqual(r['skills']['negotiate'],[3,3])
        self.assertEqual(len(r['highlights']),1)
        self.assertEqual(d,before)
        r=x.report(d,'2026-03-08',since='2026-03-08')
        self.assertEqual(r['d1'],[0,0])
        self.assertEqual(r['transfer'],[1,1])
        self.assertEqual(r['answers'],1)
        d=review(answer(play(d,day='2026-03-18'),'2026-03-18'),'2026-03-18',context='lab',outcome='failure',
                 result='partial',help='verified_none',verification='controlled')
        self.assertEqual(x.report(d,'2026-03-18',since=DAY)['transfer'],[1,2])
        self.assertTrue(d['immersion_v2']['items']['proposal']['lapsed'])
        self.assertEqual(x.report(OLD,DAY)['d7'],[0,0])

    def test_adapter(self):
        d=play()
        row=x.studio(d,0)
        self.assertEqual(row['fields']['stage'],'脱稿作答')
        self.assertEqual(row['fields']['prompt'],x.view(d)['prompt'])
        self.assertNotIn('answer',row['fields'])
        self.assertNotIn('resume',row)
        d=answer(d)
        self.assertEqual(x.studio(d,1)['fields']['stage'],'待反馈')
        done=x.studio(review(d),2)
        self.assertEqual(done['fields']['stage'],'结课')
        self.assertEqual(done['fields']['answer'],x.studio(d,1)['fields']['answer'])
        self.assertEqual(done['id'],row['id'])
        with self.assertRaises(ValueError):x.studio(d,-1)

if __name__=='__main__':
    unittest.main()
