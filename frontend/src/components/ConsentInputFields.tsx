import type { ConsentControl, ConsentInput, InitialState } from '../types/audit'

export const NO_INPUT: ConsentInput = { consent_control: 'unknown', initial_state: 'unknown' }
const CONTROLS: [ConsentControl, string][] = [['unknown', '모름'], ['present', '있음'], ['absent', '없음']]
const STATES: [InitialState, string][] = [['unknown', '모름'], ['off', '꺼짐'], ['on', '켜짐'], ['as_shown', '화면에 보이는 그대로']]
const labelOf = <T extends string>(pairs: [T, string][], value: T) => pairs.find(([key]) => key === value)?.[1] ?? value

/** '있음 · 처음 꺼짐'처럼 한 줄로 적은 입력 */
export function inputLabel(input: ConsentInput): string {
  if (input.consent_control !== 'present' || input.initial_state === 'unknown') return labelOf(CONTROLS, input.consent_control)
  return input.initial_state === 'as_shown' ? '있음 · 화면에 보이는 그대로' : `있음 · 처음 ${labelOf(STATES, input.initial_state)}`
}

/** 동의 체크박스 있음·없음·모름과, '있음'일 때의 처음 상태. value 가 null 이면 캡처 입력을 따른다(follow 가 그 이름). */
export function ConsentInputFields({ value, onChange, label, follow, disabled }: { value: ConsentInput | null; onChange: (value: ConsentInput | null) => void; label: string; follow?: string; disabled?: boolean }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <select className="field w-auto" disabled={disabled} aria-label={`${label} 동의 체크박스`} value={value?.consent_control ?? ''} onChange={(event) => onChange(event.target.value ? { consent_control: event.target.value as ConsentControl, initial_state: 'unknown' } : null)}>
        {follow !== undefined && <option value="">{follow}</option>}
        {CONTROLS.map(([key, text]) => <option key={key} value={key}>{text}</option>)}
      </select>
      {value?.consent_control === 'present' && (
        <label className="flex items-center gap-1.5 text-xs text-neutral-600">처음 상태
          <select className="field w-auto" disabled={disabled} aria-label={`${label} 처음 상태`} value={value.initial_state} onChange={(event) => onChange({ consent_control: 'present', initial_state: event.target.value as InitialState })}>
            {STATES.map(([key, text]) => <option key={key} value={key}>{text}</option>)}
          </select>
        </label>
      )}
    </div>
  )
}
