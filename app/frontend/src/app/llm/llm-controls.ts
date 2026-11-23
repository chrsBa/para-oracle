import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { type LlmChoice, LlmOptions } from './llm-options';
import { TokenUsage, compactTokens, describeUsage } from './token-usage';

/**
 * The top bar's controls for the token-efficiency tests (development only; remove this folder
 * with the test data switch before real users see the app): the chat's model and prompt, and the
 * tokens the chat on screen used so far.
 */
@Component({
  selector: 'app-llm-controls',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './llm-controls.html',
  styleUrl: './llm-controls.css',
})
export class LlmControls {
  protected readonly llm = inject(LlmOptions);
  private readonly tokens = inject(TokenUsage);

  protected readonly modelTitle = computed(() =>
    this.title(this.llm.choice('model', this.llm.model()), 'model'),
  );
  protected readonly promptTitle = computed(() =>
    this.title(this.llm.choice('prompt', this.llm.prompt()), 'prompt'),
  );
  protected readonly tokenText = computed(() => {
    const usage = this.tokens.usage();
    return `${compactTokens(usage.inputTokens)} in · ${compactTokens(usage.outputTokens)} out`;
  });
  protected readonly tokenTitle = computed(() =>
    describeUsage(this.tokens.usage(), (kind, id) => this.llm.choice(kind, id)?.label ?? id),
  );
  /** The chat ran on more than one model or prompt, so its count mixes them. */
  protected readonly mixed = computed(() => this.tokens.usage().setups.length > 1);

  private title(choice: LlmChoice | undefined, kind: 'model' | 'prompt'): string {
    if (!choice) {
      return this.llm.list.error()
        ? "Couldn't load the backend's models and prompts. Reload the page once uvicorn runs."
        : 'Loading the models and prompts…';
    }
    const words = choice.words ? ` (${choice.words.toLocaleString('en-US')} words)` : '';
    const name = kind === 'prompt' ? `${choice.label} prompt${words}` : choice.label;
    return `${name}: ${choice.note}. Applies from the next message.`;
  }
}
