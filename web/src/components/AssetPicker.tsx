import { PRESETS, type Preset } from "../lib/presets";

export function AssetPicker({ value, onChange }: { value: Preset; onChange: (p: Preset) => void }) {
  const groups = [...new Set(PRESETS.map((p) => p.group))];
  return (
    <select
      value={`${value.provider}:${value.symbol}`}
      onChange={(e) => onChange(PRESETS.find((p) => `${p.provider}:${p.symbol}` === e.target.value)!)}
    >
      {groups.map((g) => (
        <optgroup key={g} label={g}>
          {PRESETS.filter((p) => p.group === g).map((p) => (
            <option key={p.symbol} value={`${p.provider}:${p.symbol}`}>{p.label}</option>
          ))}
        </optgroup>
      ))}
    </select>
  );
}
