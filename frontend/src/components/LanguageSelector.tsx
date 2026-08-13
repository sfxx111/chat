import type { UserPreferences } from "../types/chat";


interface LanguageSelectorProps {
  value: UserPreferences["language"];
  disabled: boolean;
  onChange: (language: UserPreferences["language"]) => void;
}


export function LanguageSelector({ value, disabled, onChange }: LanguageSelectorProps) {
  return (
    <label className="language-selector">
      <span>回答</span>
      <select
        value={value}
        disabled={disabled}
        aria-label="回答语言"
        onChange={(event) => onChange(event.target.value as UserPreferences["language"])}
      >
        <option value="zh-CN">中文</option>
        <option value="en">English</option>
      </select>
    </label>
  );
}
