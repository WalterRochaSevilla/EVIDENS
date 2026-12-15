import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { environment } from '../../../environments/environment';
import { authInterceptor } from '../interceptors/auth.interceptor';
import { AuthService } from './auth.service';
import { ExamSessionService } from './exam-session.service';

describe('AuthService and authInterceptor', () => {
  beforeEach(() => {
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
  });

  it('logs in via /api/v1/auth/login, attaches Bearer header, and appends ?token to download URLs', () => {
    const auth = TestBed.inject(AuthService);
    const http = TestBed.inject(HttpClient);
    const sessions = TestBed.inject(ExamSessionService);
    const httpMock = TestBed.inject(HttpTestingController);

    let loginOk = false;
    auth.login('docente@ucb.edu.bo', 'Secreta123').subscribe((res) => (loginOk = res.ok));

    const loginReq = httpMock.expectOne(`${environment.apiUrl}/api/v1/auth/login`);
    expect(loginReq.request.method).toBe('POST');
    loginReq.flush({
      access_token: 'jwt-real-token-123',
      token_type: 'bearer',
      user: { name: 'Ing. Docente', email: 'docente@ucb.edu.bo' },
    });

    expect(loginOk).toBe(true);
    expect(auth.isAuthenticated()).toBe(true);
    expect(sessions.getDownloadUrl(10, 'video')).toBe(
      `${environment.apiUrl}/api/v1/evidence/10/download/video?token=jwt-real-token-123`
    );
    expect(sessions.buildMonitorWsUrl(7)).toContain('/ws/monitor/teacher/7?token=jwt-real-token-123');

    http.get(`${environment.apiUrl}/api/v1/sessions/active`).subscribe();
    const apiReq = httpMock.expectOne(`${environment.apiUrl}/api/v1/sessions/active`);
    expect(apiReq.request.headers.get('Authorization')).toBe('Bearer jwt-real-token-123');
    apiReq.flush(null);
    httpMock.verify();
  });
});
