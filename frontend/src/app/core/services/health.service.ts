import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { catchError, of } from 'rxjs';

import { environment } from '../../../environments/environment';
import { HealthResponse } from '../models/system.model';

@Injectable({ providedIn: 'root' })
export class HealthService {
  private readonly http = inject(HttpClient);

  readonly status = signal<HealthResponse | null>(null);
  readonly loading = signal<boolean>(false);
  readonly error = signal<string | null>(null);

  checkHealth(): void {
    this.loading.set(true);
    this.error.set(null);

    this.http
      .get<HealthResponse>(`${environment.apiUrl}/health`)
      .pipe(
        catchError(() => {
          this.error.set('Backend sin conexión (inicie uvicorn en el puerto 8000)');
          this.status.set(null);
          return of(null);
        })
      )
      .subscribe((res) => {
        if (res) {
          this.status.set(res);
        }
        this.loading.set(false);
      });
  }
}
