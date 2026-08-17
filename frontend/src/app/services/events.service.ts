import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, forkJoin, map, switchMap, of, catchError } from 'rxjs';
import { environment } from '../../environments/environment';
import { FlightEvent, IncidentRow, RiskScoreResponse } from './models';

@Injectable({ providedIn: 'root' })
export class EventsService {
  constructor(private http: HttpClient) {}

  getRecentEvents(limit = 30): Observable<FlightEvent[]> {
    return this.http.get<FlightEvent[]>(`${environment.ingestionServiceUrl}/events/recent?limit=${limit}`);
  }

  scoreEvent(event: FlightEvent): Observable<RiskScoreResponse> {
    return this.http.post<RiskScoreResponse>(`${environment.aiCoreUrl}/score`, event).pipe(
      catchError(() =>
        of<RiskScoreResponse>({
          flightId: event.flightId,
          riskScore: 0,
          severity: 'LOW',
          estRevenueAtRisk: 0,
          modelVersion: 'unreachable',
          explanation: ['ai-core unreachable — is it running on :4002?']
        })
      )
    );
  }

  /** Fetches recent events and scores each one against ai-core, merged into IncidentRows. */
  getScoredIncidents(limit = 30): Observable<IncidentRow[]> {
    return this.getRecentEvents(limit).pipe(
      switchMap((events) => {
        if (!events.length) return of<IncidentRow[]>([]);
        const scored$ = events.map((evt) =>
          this.scoreEvent(evt).pipe(
            map((score): IncidentRow => ({ ...evt, ...score }))
          )
        );
        return forkJoin(scored$);
      })
    );
  }

  simulateDisruption(flightId?: string, cause?: string) {
    return this.http.post(`${environment.ingestionServiceUrl}/simulate/disruption`, { flightId, cause });
  }

  simulateStorm(count = 30) {
    return this.http.post(`${environment.ingestionServiceUrl}/simulate/storm`, { count });
  }

  getFlights() {
    return this.http.get<any[]>(`${environment.ingestionServiceUrl}/flights`);
  }
}
