interface ModelSelectorProps {
  models: string[];
  value: string;
  disabled: boolean;
  onChange: (model: string) => void;
}


export function ModelSelector({
  models,
  value,
  disabled,
  onChange,
}: ModelSelectorProps) {
  return (
    <label className="model-selector">
      <span>模型</span>
      <select
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
      >
        {models.map((model) => (
          <option key={model} value={model}>
            {model}
          </option>
        ))}
      </select>
    </label>
  );
}
