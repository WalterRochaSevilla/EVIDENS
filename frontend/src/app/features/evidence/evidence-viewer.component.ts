import { Component, ElementRef, OnInit, computed, inject, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';

import { EvidenceItem, ObservationItem, SessionEvidenceGroup } from '../../core/models/system.model';
import { ExamSessionService } from '../../core/services/exam-session.service';
import {
  AlertEventView,
  ClipboardEventView,
  DeviceCommandsView,
  FolderCategory,
  PageSlice,
  StatusFilterMode,
  VideoChapterView,
  classifySessionFolder,
  extractAlertEvents,
  extractClipboardEvents,
  extractDeviceCommands,
  extractVideoChapters,
  isEvidenceAnnulled,
  paginateList,
} from './evidence-view.helpers';

const SESSIONS_PAGE_SIZE = 6;
const STUDENTS_PAGE_SIZE = 8;
const ALERTS_PAGE_SIZE = 5;
const OBS_PAGE_SIZE = 5;
const DEVICES_PAGE_SIZE = 3;
const COMMANDS_PAGE_SIZE = 30;

interface SessionFolderView {
  group: SessionEvidenceGroup;
  totalAlerts: number;
  totalAnnulled: number;
  studentsPage: PageSlice<EvidenceItem>;
  expanded: boolean;
}

@Component({
  selector: 'app-evidence-viewer',
  imports: [FormsModule],
  templateUrl: './evidence-viewer.component.html',
  styleUrl: './evidence-viewer.component.css',
})
export class EvidenceViewerComponent implements OnInit {
  protected readonly sessionService = inject(ExamSessionService);
  private readonly route = inject(ActivatedRoute);
  private readonly videoPlayer = viewChild<ElementRef<HTMLVideoElement>>('videoPlayer');

  protected readonly selectedId = signal<number | null>(null);
  protected readonly folderCategory = signal<FolderCategory>('all');
  protected readonly filterMode = signal<StatusFilterMode>('all');
  protected readonly searchQuery = signal<string>('');

  protected readonly sessionsPage = signal<number>(1);
  protected readonly expandedSessionId = signal<number | null>(null);
  protected readonly studentPageBySession = signal<Record<number, number>>({});

  protected readonly alertMotivoFilter = signal<string>('ALL');
  protected readonly alertsPage = signal<number>(1);
  protected readonly expandedAlertKey = signal<string | null>(null);

  protected readonly obsPage = signal<number>(1);
  protected readonly obsDraft = signal<string>('');

  protected readonly selectedDeviceTab = signal<string>('ALL');
  protected readonly devicesPage = signal<number>(1);
  protected readonly commandPageByDevice = signal<Record<string, number>>({});

  protected readonly isAnnulled = isEvidenceAnnulled;

  protected readonly filteredGroups = computed<SessionEvidenceGroup[]>(() => {
    const folder = this.folderCategory();
    const status = this.filterMode();
    const query = this.searchQuery().trim().toLowerCase();

    return this.sessionService
      .evidenceGroups()
      .filter((group) => folder === 'all' || classifySessionFolder(group) === folder)
      .map((group) => {
        const sessionMatches = Boolean(query) && group.session_name.toLowerCase().includes(query);
        const evidences = group.evidences.filter((ev) => {
          const matchesQuery = !query || sessionMatches || ev.student_name.toLowerCase().includes(query);
          const matchesStatus =
            status === 'all' ||
            (status === 'alerts' && ev.total_alerts > 0) ||
            (status === 'annulled' && isEvidenceAnnulled(ev));
          return matchesQuery && matchesStatus;
        });
        return { ...group, evidences };
      })
      .filter((group) => group.evidences.length > 0);
  });

  protected readonly pagedSessions = computed<PageSlice<SessionEvidenceGroup>>(() =>
    paginateList(this.filteredGroups(), this.sessionsPage(), SESSIONS_PAGE_SIZE)
  );

  protected readonly allEvidences = computed<EvidenceItem[]>(() =>
    this.filteredGroups().flatMap((g) => g.evidences)
  );

  protected readonly selectedEvidence = computed<EvidenceItem | null>(() => {
    const list = this.allEvidences();
    if (list.length === 0) return null;
    const id = this.selectedId();
    return (id ? list.find((e) => e.id === id) : null) ?? list[0];
  });

  protected readonly activeExpandedSessionId = computed<number | null>(() => {
    const explicit = this.expandedSessionId();
    const visible = this.pagedSessions().items;
    if (explicit !== null && visible.some((g) => g.session_id === explicit)) return explicit;
    const selectedSid = this.selectedEvidence()?.session_id ?? null;
    if (selectedSid !== null && visible.some((g) => g.session_id === selectedSid)) return selectedSid;
    return visible.find((g) => g.is_active)?.session_id ?? visible[0]?.session_id ?? null;
  });

  protected readonly sessionFolders = computed<SessionFolderView[]>(() => {
    const activeSid = this.activeExpandedSessionId();
    const pagesMap = this.studentPageBySession();
    return this.pagedSessions().items.map((group) => ({
      group,
      totalAlerts: group.evidences.reduce((sum, e) => sum + e.total_alerts, 0),
      totalAnnulled: group.evidences.filter((e) => isEvidenceAnnulled(e)).length,
      studentsPage: paginateList(group.evidences, pagesMap[group.session_id] ?? 1, STUDENTS_PAGE_SIZE),
      expanded: group.session_id === activeSid,
    }));
  });

  protected readonly videoChapters = computed<VideoChapterView[]>(() =>
    extractVideoChapters(this.selectedEvidence())
  );
  protected readonly selectedClipboard = computed<ClipboardEventView[]>(() =>
    extractClipboardEvents(this.selectedEvidence())
  );
  protected readonly selectedDevices = computed<DeviceCommandsView[]>(() =>
    extractDeviceCommands(this.selectedEvidence())
  );
  protected readonly selectedAlerts = computed<AlertEventView[]>(() =>
    extractAlertEvents(this.selectedEvidence(), this.videoChapters())
  );

  protected readonly alertMotivos = computed<string[]>(() =>
    Array.from(new Set(this.selectedAlerts().map((a) => a.motivo)))
  );

  protected readonly pagedAlerts = computed<PageSlice<AlertEventView>>(() => {
    const motivo = this.alertMotivoFilter();
    const list = motivo === 'ALL'
      ? this.selectedAlerts()
      : this.selectedAlerts().filter((a) => a.motivo === motivo);
    return paginateList(list, this.alertsPage(), ALERTS_PAGE_SIZE);
  });

  protected readonly pagedObservations = computed<PageSlice<ObservationItem>>(() =>
    paginateList(this.selectedEvidence()?.observations ?? [], this.obsPage(), OBS_PAGE_SIZE)
  );

  protected readonly pagedDevices = computed<PageSlice<DeviceCommandsView>>(() => {
    const tab = this.selectedDeviceTab();
    const all = this.selectedDevices();
    if (tab !== 'ALL') {
      const single = all.filter((d) => d.device === tab);
      return paginateList(single, 1, DEVICES_PAGE_SIZE);
    }
    return paginateList(all, this.devicesPage(), DEVICES_PAGE_SIZE);
  });

  ngOnInit(): void {
    const queryId = Number(this.route.snapshot.queryParamMap.get('id'));
    if (queryId > 0) this.selectedId.set(queryId);
    this.sessionService.loadEvidences();
  }

  protected setFolderCategory(cat: FolderCategory): void {
    this.folderCategory.set(cat);
    this.sessionsPage.set(1);
  }

  protected setFilterMode(mode: StatusFilterMode): void {
    this.filterMode.set(mode);
    this.sessionsPage.set(1);
  }

  protected setSearchQuery(value: string): void {
    this.searchQuery.set(value);
    this.sessionsPage.set(1);
  }

  protected toggleFolder(sessionId: number): void {
    const current = this.activeExpandedSessionId();
    this.expandedSessionId.set(current === sessionId ? -1 : sessionId);
  }

  protected setStudentPage(sessionId: number, page: number): void {
    this.studentPageBySession.update((map) => ({ ...map, [sessionId]: page }));
  }

  protected selectEvidence(ev: EvidenceItem): void {
    this.selectedId.set(ev.id);
    this.expandedSessionId.set(ev.session_id);
    this.alertMotivoFilter.set('ALL');
    this.alertsPage.set(1);
    this.expandedAlertKey.set(null);
    this.obsPage.set(1);
    this.obsDraft.set('');
    this.selectedDeviceTab.set('ALL');
    this.devicesPage.set(1);
    this.commandPageByDevice.set({});
  }

  protected setAlertMotivo(motivo: string): void {
    this.alertMotivoFilter.set(motivo);
    this.alertsPage.set(1);
    this.expandedAlertKey.set(null);
  }

  protected toggleAlertAndSeek(key: string, alert: AlertEventView): void {
    this.expandedAlertKey.update((curr) => (curr === key ? null : key));
    if (alert.videoSeg !== null) this.seekToChapter(alert.videoSeg);
  }

  protected seekToChapter(seconds: number): void {
    const videoEl = this.videoPlayer()?.nativeElement;
    if (!videoEl) return;
    videoEl.currentTime = Math.max(0, seconds);
    const playResult = typeof videoEl.play === 'function' ? videoEl.play() : undefined;
    if (playResult && typeof playResult.catch === 'function') {
      void playResult.catch(() => undefined);
    }
  }

  protected submitObservation(tokenId: number): void {
    const text = this.obsDraft().trim();
    if (!text) return;
    this.sessionService.addStationObservation(tokenId, text, true);
    this.obsDraft.set('');
  }

  protected selectDeviceTab(device: string): void {
    this.selectedDeviceTab.set(device);
    this.devicesPage.set(1);
  }

  protected getCommandPage(dev: DeviceCommandsView): PageSlice<string> {
    const p = this.commandPageByDevice()[dev.device] ?? 1;
    return paginateList(dev.commands, p, COMMANDS_PAGE_SIZE);
  }

  protected setCommandPage(device: string, page: number): void {
    this.commandPageByDevice.update((map) => ({ ...map, [device]: page }));
  }
}
