import { PRESETS, type Preset } from "../lib/presets";

const key = (p: Preset) => `${p.provider}:${p.symbol}`;

/** 기본 종목 + 관심 종목(extra) 선택. 관심 종목은 맨 위 묶음. */
export function AssetPicker({ value, onChange, extra = [] }: { value: Preset; onChange: (p: Preset) => void; extra?: Preset[] }) {
  const all = [...extra, ...PRESETS.filter((p) => !extra.some((e) => key(e) === key(p)))];
  if (!all.some((p) => key(p) === key(value))) all.unshift(value);
  const groups = [...new Set(all.map((p) => p.group))];
  return (
    <select value={key(value)} onChange={(e) => onChange(all.find((p) => key(p) === e.target.value)!)}>
      {groups.map((g) => (
        <optgroup key={g} label={g}>
          {all.filter((p) => p.group === g).map((p) => <option key={key(p)} value={key(p)}>{p.label}</option>)}
        </optgroup>
      ))}
    </select>
  );
}
