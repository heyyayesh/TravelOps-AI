import { Component, OnDestroy, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { interval, Subscription } from 'rxjs';
import { EventsService } from '../services/events.service';
import { IncidentRow } from '../services/models';

export type LlmStatus = 'ollama' | 'groq' | 'fallback' | 'unknown';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss'
})
export class DashboardComponent implements OnInit, OnDestroy {
  incidents: IncidentRow[] = [];
  loading = false;
  pollSub?: Subscription;
  selected: IncidentRow | null = null;
  flightIdInput = '';
  errorMsg = '';
  llmStatus: LlmStatus = 'unknown';

  readonly severityOrder: Record<string, number> = { CRITICAL: 3, HIGH: 2, MEDIUM: 1, LOW: 0 };

  constructor(private eventsService: EventsService) {}

  ngOnInit(): void {
    this.refresh();
    this.refreshHealth();
    // Day 1 polling is fine for the build phase — swap for the SSE/WebSocket
    // stream on Day 3 so the dashboard updates without a fixed interval.
    this.pollSub = interval(4000).subscribe(() => {
      this.refresh();
      this.refreshHealth();
    });
  }

  ngOnDestroy(): void {
    this.pollSub?.unsubscribe();
  }

  /** Queries ai-core /health to determine which LLM backend is live (or if it's stubbed). */
  refreshHealth(): void {
    this.eventsService.getHealth().subscribe((health) => {
      if (!health) {
        this.llmStatus = 'unknown';
      } else if (!health.llmConfigured) {
        this.llmStatus = 'fallback';
      } else if (health.llmProvider === 'groq') {
        this.llmStatus = 'groq';
      } else {
        this.llmStatus = 'ollama'; // default provider when configured
      }
    });
  }

  get llmStatusLabel(): string {
    switch (this.llmStatus) {
      case 'ollama':   return 'Ollama (local)';
      case 'groq':     return 'Groq (cloud)';
      case 'fallback': return 'Fallback — LLM stubbed';
      default:         return 'ai-core unreachable';
    }
  }

  refresh(): void {
    this.loading = true;
    this.eventsService.getScoredIncidents(40).subscribe({
      next: (rows) => {
        this.incidents = rows
          .filter((r) => r.status !== 'ON_TIME')
          .sort((a, b) => this.severityOrder[b.severity] - this.severityOrder[a.severity] || b.riskScore - a.riskScore);
        this.loading = false;
        this.errorMsg = '';
      },
      error: () => {
        this.loading = false;
        this.errorMsg = 'Could not reach ingestion-service (localhost:4001). Is it running?';
      }
    });
  }

  triggerDisruption(): void {
    this.eventsService.simulateDisruption(this.flightIdInput || undefined, 'WEATHER').subscribe(() => {
      setTimeout(() => this.refresh(), 800);
    });
  }

  triggerStorm(): void {
    this.eventsService.simulateStorm(25).subscribe(() => {
      setTimeout(() => this.refresh(), 1500);
    });
  }

  select(row: IncidentRow): void {
    this.selected = row;
  }

  closeDrilldown(): void {
    this.selected = null;
  }

  severityClass(severity: string): string {
    return 'sev-' + severity.toLowerCase();
  }

  get criticalCount(): number {
    return this.incidents.filter((i) => i.severity === 'CRITICAL').length;
  }
  get highCount(): number {
    return this.incidents.filter((i) => i.severity === 'HIGH').length;
  }
  get totalPassengersAffected(): number {
    return this.incidents.reduce((sum, i) => sum + i.passengerCount, 0);
  }
}
