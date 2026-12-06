import { ArrowUpRight } from 'lucide-react';

export default function ReferenceLink({ href, className = '', children, ...props }) {
  return (
    <a href={href} className={`reference-link ${className}`.trim()} {...props}>
      <span>{children}{' '}<ArrowUpRight size="1em" aria-hidden="true" /></span>
    </a>
  );
}
