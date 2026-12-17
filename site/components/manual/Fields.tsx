import { capital, scale, words } from "../../lib/forms.js";
import type { Field, Values } from "../../lib/types";

interface Props {
  /** What its inputs' ids start with. */
  prefix: string;
  /** What the inputs hold, by name. */
  values: Values;
  onChange: (name: string, value: string | boolean) => void;
  disabled?: boolean;
  /** A click on a field that is a button. */
  onButton?: () => void;
}

/** Fields of forms.js as the platform's own controls, each with its label and any hint tied to it
 * by `aria-describedby`, its words starting with a capital. */
export function Fields({ fields, ...props }: { fields: Field[] } & Props) {
  return fields.map((field) => (
    <FieldInput key={field.name ?? field.legend ?? field.label} field={field} {...props} />
  ));
}

export function FieldInput({ field, prefix, values, onChange, disabled, onButton }: { field: Field } & Props) {
  const { type, name = "", label = "", hint, options = [], min, max, step, required } = field;
  const id = `${prefix}-${field.name ?? field.legend ?? label}`.replace(/[^\w-]/g, "_");
  const described = hint ? `${id}-hint` : undefined;
  const hinted = hint && (
    <p id={described} className="hint">
      {capital(hint)}
    </p>
  );
  const labelled = <label htmlFor={id}>{capital(label)}</label>;
  const input = { id, name, min, max, step, required, disabled, "aria-describedby": described };
  const value = String(values[name] ?? "");
  switch (type) {
    case "group":
      return (
        <fieldset aria-describedby={described}>
          <legend>{capital(field.legend ?? "")}</legend>
          {hinted}
          <Fields fields={field.fields ?? []} prefix={id} values={values} onChange={onChange} />
        </fieldset>
      );
    case "radio":
      return (
        <fieldset aria-describedby={described}>
          <legend>{capital(label)}</legend>
          {hinted}
          {options.map((option, index) => (
            <div key={option.value} className="choice">
              <input
                type="radio"
                id={`${id}-${index}`}
                // Its own id, as below: two tracks of a song can ask the same.
                name={id}
                value={option.value}
                checked={option.value === value}
                required={required}
                onChange={() => onChange(name, option.value)}
              />
              <label htmlFor={`${id}-${index}`}>{capital(option.label)}</label>
            </div>
          ))}
        </fieldset>
      );
    case "segments":
      // A choice of a few as the design's row of option buttons: native radios, named after their
      // own id so no other group on the page shares their name.
      return (
        <fieldset className="field segments" aria-describedby={described}>
          <legend>{capital(label)}</legend>
          {hinted}
          <div className="options">
            {options.flatMap((option, index) => [
              <input
                key={option.value}
                type="radio"
                id={`${id}-${index}`}
                name={id}
                value={option.value}
                checked={option.value === value}
                disabled={disabled}
                onChange={() => onChange(name, option.value)}
              />,
              <label key={`${option.value}-label`} htmlFor={`${id}-${index}`}>
                {capital(option.label)}
              </label>,
            ])}
          </div>
        </fieldset>
      );
    case "checkbox":
      return (
        <div className="field check">
          <input
            type="checkbox"
            {...input}
            checked={values[name] === true}
            onChange={(event) => onChange(name, event.target.checked)}
          />
          {labelled}
          {hinted}
        </div>
      );
    case "select":
      return (
        <div className="field">
          {labelled}
          <select
            id={id}
            name={name}
            required={required}
            aria-describedby={described}
            value={value}
            onChange={(event) => onChange(name, event.target.value)}
          >
            {options.map((option) => (
              <option key={option.value} value={option.value}>
                {capital(option.label)}
              </option>
            ))}
          </select>
          {hinted}
        </div>
      );
    case "range":
      // Its label and value on one row of one height, so sliders side by side line up, and its
      // ends' meaning under it, which its words already say to assistive technology.
      return (
        <div className="field range">
          <div className="row">
            {labelled}
            <output htmlFor={id} className="pill">
              {capital(words(name, value))}
            </output>
          </div>
          <input
            type="range"
            {...input}
            value={value}
            aria-valuetext={words(name, value)}
            onChange={(event) => onChange(name, event.target.value)}
          />
          <p className="scale" aria-hidden="true">
            {scale(name).map((end, at) => (
              <span key={at}>{capital(end)}</span>
            ))}
          </p>
          {hinted}
        </div>
      );
    case "button":
      return (
        <button type="button" className="retro-btn btn" name={name} onClick={onButton}>
          {label}
        </button>
      );
    case "list":
      return (
        <div>
          <p>{capital(label)}</p>
          <ul>
            {(field.items ?? []).map((item) => (
              <li key={item}>{capital(item)}</li>
            ))}
          </ul>
        </div>
      );
    default:
      return (
        <div className="field">
          {labelled}
          <input type={type} {...input} value={value} onChange={(event) => onChange(name, event.target.value)} />
          {hinted}
        </div>
      );
  }
}
