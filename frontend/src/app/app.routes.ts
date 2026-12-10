import { Routes } from '@angular/router';

import { authGuard } from './core/guards/auth.guard';
import { LoginComponent } from './features/auth/login.component';
import { EvidenceViewerComponent } from './features/evidence/evidence-viewer.component';
import { ExamDashboardComponent } from './features/exam/exam-dashboard.component';
import { LandingComponent } from './features/landing/landing.component';
import { LiveMonitorComponent } from './features/monitor/live-monitor.component';

export const routes: Routes = [
  { path: '', component: LandingComponent },
  { path: 'login', component: LoginComponent },
  { path: 'sesiones', component: ExamDashboardComponent, canActivate: [authGuard] },
  { path: 'monitor', component: LiveMonitorComponent, canActivate: [authGuard] },
  { path: 'evidencias', component: EvidenceViewerComponent, canActivate: [authGuard] },
  { path: '**', redirectTo: '' },
];
