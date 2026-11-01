import { ChangeDetectionStrategy, Component } from '@angular/core';
import { ChatPanel } from './chat/chat-panel';
import { MapPanel } from './map/map-panel';

@Component({
  selector: 'app-root',
  imports: [ChatPanel, MapPanel],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {}
