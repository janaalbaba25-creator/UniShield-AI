import logging
import os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from app.models.schemas import ScanRequest, ScanResponse, LocalTestScanRequest, LocalTestTargetScanRequest
from app.security import abuse
from app.scanner.engine import ScanDeadlineExceeded, assess, assess_local_test, assess_local_test_target
from app.security.url_guard import UnsafeTarget

logging.basicConfig(level=os.getenv('LOG_LEVEL','INFO'), format='%(levelname)s %(name)s %(message)s')
log=logging.getLogger('unishield')
app=FastAPI(title='UniShield AI API',version='0.1.0')
origin=os.getenv('FRONTEND_ORIGIN','http://localhost:5173')
app.add_middleware(CORSMiddleware,allow_origins=[origin],allow_credentials=False,allow_methods=['GET','POST'],allow_headers=['Content-Type'])
def _is_vercel_environment() -> bool:
    return os.getenv('VERCEL') == '1' or bool(os.getenv('VERCEL_ENV','').strip())

def _is_production_environment() -> bool:
    return os.getenv('ENVIRONMENT','').lower() == 'production' or os.getenv('ENV','').lower() == 'production' or os.getenv('VERCEL_ENV','').lower() == 'production'

@app.get('/health')
async def health(): return {'status':'ok','service':'unishield-api'}

@app.post('/api/scan',response_model=ScanResponse)
async def scan(body:ScanRequest,request:Request):
    if not body.authorization_confirmed:
        raise HTTPException(403,'Confirm that you own this website or have explicit permission to assess it.')
    hosted=_is_vercel_environment() or _is_production_environment()
    if hosted and (
        os.getenv('UNISHIELD_PUBLIC_SCANNING_ENABLED') != '1'
        or os.getenv('UNISHIELD_VERCEL_WAF_ACTIVE') != '1'
    ):
        # Fail closed until the Vercel edge rule is published and explicitly
        # acknowledged in deployment configuration. Client acknowledgement is
        # not authentication and the local guard is not shared across instances.
        raise HTTPException(503,'Public assessments are disabled until edge abuse protection is active.')
    try:
        client=abuse.client_ip_for_request(request,require_vercel_header=hosted)
    except abuse.AbuseProtectionUnavailable as exc:
        log.warning('Assessment client address unavailable (%s)',type(exc).__name__)
        raise HTTPException(503,'Public assessments are temporarily unavailable.') from exc
    if not abuse.reserve_rate_limit(client,maximum=3,window_seconds=600):
        raise HTTPException(429,'Assessment limit reached. Try again later.')
    lease=abuse.acquire_concurrency(maximum=2,lease_seconds=70)
    if lease is None:
        raise HTTPException(429,'Assessment capacity is busy. Try again shortly.')
    try: return await assess(str(body.target))
    except ScanDeadlineExceeded as exc:
        log.info('Assessment deadline exceeded')
        raise HTTPException(504,'Assessment exceeded its time limit. Try again later.') from exc
    except UnsafeTarget as exc: raise HTTPException(400,str(exc)) from exc
    except Exception as exc:
        log.warning('Assessment failed (%s)',type(exc).__name__)
        raise HTTPException(502,'Assessment could not be completed safely. Check target availability and try again.') from exc
    finally:
        abuse.release_concurrency(lease)

@app.post('/api/test-scan',response_model=ScanResponse)
async def local_test_scan(body:LocalTestScanRequest,request:Request):
    if os.getenv('UNISHIELD_ENABLE_LOCAL_TESTS')!='1' or _is_vercel_environment() or _is_production_environment():
        raise HTTPException(404,'Local scanner test mode is disabled.')
    client=request.client.host if request.client else ''
    if client not in {'127.0.0.1','::1'}:
        raise HTTPException(403,'Local scanner tests are available only from this device.')
    try:
        http_port=int(os.getenv('UNISHIELD_TEST_HTTP_PORT','18765'))
        https_port=int(os.getenv('UNISHIELD_TEST_HTTPS_PORT','18766'))
        if http_port==https_port or not all(49152<=port<=65535 for port in (http_port,https_port)):
            raise HTTPException(503,'Local fixture ports must be distinct dynamically assigned loopback ports.')
        if not os.getenv('UNISHIELD_TEST_FIXTURE_TOKEN'):
            raise HTTPException(503,'Local fixture identity is not configured.')
        return await assess_local_test(body.scenario,http_port,https_port)
    except HTTPException:
        raise
    except UnsafeTarget as exc:
        raise HTTPException(400,f'Local test scenario was safely blocked: {exc}') from exc
    except Exception as exc:
        log.warning('Local test assessment failed (%s)',type(exc).__name__)
        raise HTTPException(502,'Local test server is unavailable or the scenario failed.') from exc

@app.post('/api/test-target-scan',response_model=ScanResponse)
async def local_test_target_scan(body:LocalTestTargetScanRequest,request:Request):
    if os.getenv('UNISHIELD_ENABLE_TEST_TARGET')!='1' or _is_vercel_environment() or _is_production_environment():
        raise HTTPException(404,'The dedicated local test website is disabled.')
    client=request.client.host if request.client else ''
    if client not in {'127.0.0.1','::1'}:
        raise HTTPException(403,'The dedicated local test website is available only from this device.')
    try:
        http_port=int(os.getenv('UNISHIELD_TARGET_HTTP_PORT','0'))
        https_port=int(os.getenv('UNISHIELD_TARGET_HTTPS_PORT','0'))
        if http_port==https_port or not all(49152<=port<=65535 for port in (http_port,https_port)):
            raise HTTPException(503,'Dedicated test website ports are not configured safely.')
        token=os.getenv('UNISHIELD_TARGET_FIXTURE_TOKEN','')
        ca_file=Path(os.getenv('UNISHIELD_TARGET_CA_FILE',''))
        if not token or not ca_file.is_file():
            raise HTTPException(503,'Dedicated test website identity or local CA is not configured.')
        return await assess_local_test_target(body.target,http_port,https_port,token,str(ca_file))
    except HTTPException:
        raise
    except UnsafeTarget as exc:
        raise HTTPException(400,f'Dedicated test website target was safely blocked: {exc}') from exc
    except Exception as exc:
        log.warning('Dedicated local test website assessment failed (%s)',type(exc).__name__)
        raise HTTPException(502,'Dedicated local test website is unavailable or the scenario failed.') from exc

@app.get('/api/scan/{scan_id}')
async def scan_by_id(scan_id:str): raise HTTPException(404,'Assessment history is session-only and this scan was not found.')

@app.post('/api/report')
async def report(): raise HTTPException(501,'Report persistence is not enabled. Export the results page using Print to PDF.')
