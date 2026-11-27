import os, secrets, subprocess, sys, tempfile, time, socket
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright, expect

OUT=Path('evidence'); OUT.mkdir(exist_ok=True)
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
base=f'http://127.0.0.1:{port}'; pw=secrets.token_urlsafe(28)
with tempfile.TemporaryDirectory() as tmp:
    env={**os.environ,'SV_ADMIN_PASSWORD':pw,'DATABASE_URL':f'sqlite:///{tmp}/browser.db','SV_STALE_SECONDS':'5','SV_OFFLINE_SECONDS':'8'}
    server=subprocess.Popen([sys.executable,'run.py','--port',str(port)],env=env)
    try:
        for _ in range(100):
            try:
                if httpx.get(base+'/api/health').is_success: break
            except httpx.ConnectError: pass
            time.sleep(.08)
        with sync_playwright() as p:
            b=p.chromium.launch(); ac=b.new_context(viewport={'width':1440,'height':1000}); admin=ac.new_page(); phone_context=b.new_context(**p.devices['Pixel 7'],geolocation={'latitude':15.3694,'longitude':44.191},permissions=['geolocation']); phone=phone_context.new_page(); errors=[]
            for page in (admin,phone): page.on('pageerror',lambda e:errors.append(str(e)))
            admin.goto(base); admin.screenshot(path=OUT/'01-home.png'); admin.click('#to-admin'); admin.fill('#password',pw); admin.locator('#login-form button').click(); expect(admin.locator('#cards')).to_contain_text('أجهزة مسجلة'); admin.click('#make-invite'); expect(admin.locator('#invite')).to_be_visible(); assert admin.locator('#qr').evaluate('(img)=>img.decode().then(()=>img.naturalWidth>0)'); invite=admin.input_value('#invite-link'); phone.goto(invite); assert '#join' not in phone.url; phone.fill('#device-name','هاتف محاكاة Chromium');phone.fill('#owner','مشارك اختباري');phone.locator('#join-form button').click();expect(phone.locator('#phone-state')).to_contain_text('بانتظار القبول');admin.get_by_role('button',name='اعتماد',exact=True).click();expect(phone.locator('#sensor-choice')).to_be_enabled(timeout=9000)
            for k in ('presence','location','motion'):phone.check('#'+k)
            phone.locator('#consent-form button').click(); expect(phone.locator('#phone-caps')).to_contain_text('الموقع: قراءة فعلية',timeout=12000)
            admin.get_by_role('button',name='هاتف محاكاة Chromium · مشارك اختباري').click();expect(admin.locator('#details')).to_contain_text('15.36940',timeout=11000)
            t=time.perf_counter(); sensor=phone_context.new_cdp_session(phone);sensor.send('Emulation.setGeolocationOverride',{'latitude':15.37111,'longitude':44.19211,'accuracy':7});expect(admin.locator('#details')).to_contain_text('15.37111',timeout=12000); print(f'dashboard_from_browser_geo_change_ms={(time.perf_counter()-t)*1000:.1f}')
            phone_context.set_offline(True); expect(admin.locator('#devices')).to_contain_text('غير متصل',timeout=16000)
            sensor.send('Emulation.setGeolocationOverride',{'latitude':15.37222,'longitude':44.19322,'accuracy':8}); expect(phone.locator('#phone-metrics')).to_contain_text('إعادة الاتصال',timeout=10000)
            phone_context.set_offline(False); expect(admin.locator('#details')).to_contain_text('15.37222',timeout=14000); expect(admin.locator('#devices')).to_contain_text('متصل',timeout=6500);admin.locator('#report').click();expect(admin.locator('#report-out')).to_contain_text('لا تكفي قياسات التسارع');admin.locator('#revoke').click();admin.screenshot(path=OUT/'02-dashboard-simulated.png',full_page=True);phone.screenshot(path=OUT/'03-phone-simulated.png',full_page=True);
            phone.click('#stop');expect(phone.locator('#phone-metrics')).to_contain_text('تم السحب');expect(admin.locator('#details')).not_to_contain_text('15.37222',timeout=9000);assert not errors,errors
            print('PASS: landing, QR rendering, join, approval, geolocation, dashboard update, offline/recovery, storage view, analytics fallback, revoke. Chromium simulation, no physical phone.')
            b.close()
    finally:
        server.terminate();server.wait(timeout=10)
