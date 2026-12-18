import { Fields } from "./Fields";
import type { Asked } from "./useManual";

/** Each open request's message and form, its inputs drawn afresh each time. */
export function Requests(props: {
  asked: Asked;
  prefix: string;
  onChange: (name: string, value: string | boolean) => void;
  /** Back to the kits, from a request that another kit can answer. */
  onKits?: () => void;
}) {
  const { asked, prefix, onChange, onKits } = props;
  return asked.forms.map(({ message, fields }, index) => (
    <div key={`${asked.at}-${index}`} className="request">
      <p>{message}</p>
      <Fields
        fields={fields}
        prefix={`${prefix}-${index}`}
        values={asked.values}
        onChange={onChange}
        onButton={onKits}
      />
    </div>
  ));
}
