import { useId } from "react";

interface ComboBoxProps {
  value: string;
  onChange: (value: string) => void;
  options: string[];
  optionLabels?: Record<string, string>;
  placeholder?: string;
  label?: string;
  disabled?: boolean;
}

/**
 * A native "select or type" control: the datalist offers suggestions while the
 * input still accepts any manual value (required for new/unknown IDs).
 */
export function ComboBox({ value, onChange, options, optionLabels, placeholder, label, disabled }: ComboBoxProps) {
  const listId = `combo-${useId().replace(/:/g, "_")}`;
  return (
    <>
      <input
        list={listId}
        value={value}
        placeholder={placeholder}
        aria-label={label}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
      />
      <datalist id={listId}>
        {options.map((option) => (
          <option key={option} value={option}>
            {optionLabels?.[option]}
          </option>
        ))}
      </datalist>
    </>
  );
}