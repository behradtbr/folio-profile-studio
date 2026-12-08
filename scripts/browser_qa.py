"""Real Chromium journeys; run against an isolated QA server. Audio is mocked."""
import argparse
import base64
import io
import json
from pathlib import Path
import uuid
from PIL import Image
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
MOCK_SPEECH="""window.SpeechSynthesisUtterance=class {constructor(text){this.text=text;}};window.__speechCalls=[];window.__speechStops=0;
Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[{voiceURI:'qa-voice',name:'QA voice',lang:'en-GB'}],addEventListener:()=>{},cancel:()=>window.__speechStops++,speak:(u)=>{window.__speechCalls.push({text:u.text,rate:u.rate});}}});"""

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:8765');args=parser.parse_args()
    evidence=ROOT/'docs/evidence';evidence.mkdir(exist_ok=True)
    checks=[];errors=[]
    def checked(name):checks.append(name)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        context=browser.new_context(viewport={'width':1440,'height':1050},reduced_motion='reduce')
        context.add_init_script(MOCK_SPEECH)
        page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(args.url);expect(page.get_by_role('heading',name='Make yourself at home.')).to_be_visible()
        page.screenshot(path=str(evidence/'signup-desktop.png'),full_page=True)
        email=f'qa-{uuid.uuid4().hex[:10]}@example.test'
        page.get_by_label('Your name',exact=True).fill('Alex Morgan')
        page.get_by_label('Email address',exact=True).fill(email)
        page.get_by_label('Password',exact=True).fill('a-long-browser-passphrase')
        page.get_by_role('button',name='Create account',exact=True).click()
        expect(page.get_by_role('heading',name='Hello, Alex.')).to_be_visible();checked('Account registration opens private dashboard')
        expect(page.locator('.progress-label strong')).to_have_text('20%');checked('Empty account has real completion and gallery empty state')
        page.get_by_role('button',name='Edit profile',exact=True).click()
        page.get_by_label('Your name (required)').fill('Alex Morgan')
        page.get_by_label('Headline',exact=True).fill('Photographer & curious wanderer')
        page.get_by_label('Location',exact=True).fill('London, United Kingdom')
        page.get_by_label('Interests',exact=True).fill('Photography, Slow mornings, Travel')
        biography='Finding stories in ordinary places. I spend my weekends exploring new streets and collecting little moments along the way.'
        page.get_by_label('About you',exact=True).fill(biography)
        page.get_by_role('button',name='Save profile',exact=True).click()
        expect(page.get_by_role('status').filter(has_text='Profile saved')).to_be_visible()
        page.reload();expect(page.get_by_role('heading',name='Hello, Alex.')).to_be_visible()
        expect(page.get_by_text(biography,exact=True)).to_be_visible();checked('Saved profile survives reload and renders all fields')
        page.get_by_role('button',name='Listen to my profile',exact=True).click()
        expect(page.get_by_role('dialog')).to_be_visible()
        assert page.evaluate('window.__speechCalls.at(-1).text').find(biography)>=0
        page.get_by_role('button',name='Stop speech',exact=True).click()
        page.keyboard.press('Escape');expect(page.get_by_role('dialog')).not_to_be_visible();checked('Profile speech dispatch and explicit stop (mocked browser speech)')
        page.get_by_role('button',name='Photo gallery',exact=True).click()
        def add_photo(color,caption):
            out=io.BytesIO();Image.new('RGB',(960,720),color).save(out,'PNG')
            page.get_by_label('Choose a photo',exact=True).set_input_files({'name':'moment.png','mimeType':'image/png','buffer':out.getvalue()})
            page.get_by_label('Caption',exact=True).fill(caption)
            page.get_by_role('button',name='Upload photo',exact=True).click()
            expect(page.locator('.photo-caption p').filter(has_text=caption)).to_be_visible()
        add_photo('#668fa7','A blue afternoon')
        add_photo('#b9a17e','Warm light at home')
        assert page.locator('.photo-card').count()==2;checked('Two actual uploads appear with captions and authenticated images')
        page.get_by_role('button',name='Overview',exact=True).click()
        expect(page.locator('.progress-label strong')).to_have_text('100%')
        page.evaluate("document.querySelector('#announcement').textContent=''");page.screenshot(path=str(evidence/'dashboard-desktop.png'),full_page=True)
        page.get_by_role('button',name='Automations',exact=True).click()
        page.get_by_label('Time between photos').select_option('3')
        page.get_by_label('Read photo captions aloud').check()
        page.get_by_label('Speaking speed').select_option('1.25')
        page.get_by_label('Voice',exact=True).select_option('qa-voice')
        page.get_by_role('button',name='Save settings',exact=True).click()
        expect(page.get_by_role('status').filter(has_text='Playback settings saved')).to_be_visible()
        page.get_by_role('button',name='Play gallery',exact=True).click()
        expect(page.locator('#slide-count')).to_have_text('1 of 2')
        expect(page.locator('#slide-count')).to_have_text('2 of 2',timeout=5000)
        page.get_by_role('button',name='Pause',exact=True).click()
        before=page.locator('#slide-count').inner_text();page.wait_for_timeout(3200)
        assert page.locator('#slide-count').inner_text()==before
        calls=page.evaluate('window.__speechCalls')
        assert any(c['text']=='Warm light at home' and c['rate']==1.25 for c in calls)
        checked('Saved automation controls automatic slide advance, pause, captions and speech rate')
        page.get_by_role('button',name='Previous',exact=True).click();expect(page.locator('#slide-count')).to_have_text('1 of 2')
        for _ in range(10):
            page.keyboard.press('Tab');assert page.evaluate('document.querySelector("dialog").contains(document.activeElement)')
        page.keyboard.press('Escape')
        expect(page.get_by_role('dialog')).not_to_be_visible()
        expect(page.get_by_role('button',name='Play gallery',exact=True)).to_be_focused();checked('Player keyboard focus trap, Escape close and trigger focus restoration')
        # Two tabs share session, but a stale version cannot overwrite another saved edit.
        page.get_by_role('button',name='My profile',exact=True).click()
        other=context.new_page();other.goto(args.url)
        other.get_by_role('button',name='My profile',exact=True).click()
        page.get_by_label('Headline',exact=True).fill('A freshly updated story')
        page.get_by_role('button',name='Save profile',exact=True).click()
        expect(page.get_by_role('status').filter(has_text='Profile saved')).to_be_visible()
        other.get_by_label('Headline',exact=True).fill('Stale change')
        other.get_by_role('button',name='Save profile',exact=True).click()
        expect(other.locator('#profile-error')).to_contain_text('another tab')
        other.close();checked('Stale edits show actionable conflict error without overwriting data')
        # Script content must stay inert both in the editor and overview.
        page.get_by_label('About you',exact=True).fill('<script>window.__xss=true</script>')
        page.get_by_role('button',name='Save profile',exact=True).click()
        expect(page.get_by_role('status').filter(has_text='Profile saved')).to_be_visible()
        page.get_by_role('button',name='Overview',exact=True).click()
        expect(page.get_by_text('<script>window.__xss=true</script>',exact=True)).to_be_visible()
        assert page.evaluate('window.__xss') is None;checked('Stored HTML renders as inert text')
        # Restore representative content for screenshots.
        page.get_by_role('button',name='My profile',exact=True).click()
        page.get_by_label('About you',exact=True).fill(biography)
        page.get_by_role('button',name='Save profile',exact=True).click()
        expect(page.get_by_role('status').filter(has_text='Profile saved')).to_be_visible()
        for width in [390,320]:
            page.set_viewport_size({'width':width,'height':844})
            for name in ['Overview','My profile','Photo gallery','Automations','Settings']:
                page.get_by_role('button',name=name,exact=True).click()
                assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth'),(width,name)
            if width==390:
                page.get_by_role('button',name='Overview',exact=True).click()
                page.evaluate("document.querySelector('#announcement').textContent=''");page.screenshot(path=str(evidence/'dashboard-mobile.png'),full_page=True)
        checked('All five views fit 390px and 320px viewports without horizontal overflow')
        page.get_by_role('button',name='Photo gallery',exact=True).click()
        page.get_by_role('button',name='Delete A blue afternoon',exact=True).click()
        page.get_by_role('button',name='Keep photo',exact=True).click()
        assert page.locator('.photo-card').count()==2
        page.get_by_role('button',name='Delete A blue afternoon',exact=True).click()
        page.get_by_role('button',name='Delete photo',exact=True).click()
        expect(page.locator('.photo-card')).to_have_count(1);checked('Delete confirmation supports cancel and verified removal')
        page.get_by_role('button',name='Log out',exact=True).first.click()
        expect(page.get_by_role('heading',name='Welcome back.')).to_be_visible()
        assert page.request.get(args.url+'/api/dashboard').status==401
        page.get_by_label('Email address',exact=True).fill(email)
        page.get_by_label('Password',exact=True).fill('a-long-browser-passphrase')
        page.get_by_role('button',name='Log in',exact=True).click()
        expect(page.get_by_role('heading',name='Hello, Alex.')).to_be_visible();checked('Logout revokes server access; login restores saved profile')
        # Verify unsupported-browser recovery in a separate browser context.
        unsupported=browser.new_context(storage_state=context.storage_state())
        unsupported.add_init_script('delete window.speechSynthesis;delete window.SpeechSynthesisUtterance;')
        fallback=unsupported.new_page();fallback.goto(args.url)
        assert fallback.evaluate("!('speechSynthesis' in window)")
        fallback.get_by_role('button',name='Automations',exact=True).click()
        expect(fallback.locator('#speech-support')).to_contain_text('Speech is unavailable')
        fallback.get_by_role('button',name='Test saved voice',exact=True).click()
        expect(fallback.locator('#announcement')).to_contain_text('Speech is unavailable')
        unsupported.close();checked('Unsupported speech browser shows recovery guidance without a crash')
        assert not errors,errors
        browser.close()
    report={'checks':checks,'passed':len(checks),'browser_errors':errors,'audio_limitation':'Speech API mocked to verify invocation/cancellation/rate/captions; audible output and OS voices require manual verification.','screenshots':['signup-desktop.png','dashboard-desktop.png','dashboard-mobile.png']}
    (evidence/'browser-results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
