import React from 'react';

const AvitoIcon = (props) => (
  <svg
    width={props.size || 20}
    height={props.size || 20}
    viewBox="0 0 24 24"
    style={{ display: 'inline-block', verticalAlign: 'middle', ...props.style }}
    xmlns="http://www.w3.org/2000/svg"
    {...props}
  >
    {/* Фиолетовый круг (слева сверху) */}
    <circle cx="8" cy="7" r="2" fill="#A259FF" />
    {/* Синий круг (справа сверху) */}
    <circle cx="14.5" cy="7.5" r="3" fill="#00A7F7" />
    {/* Зелёный круг (слева снизу) */}
    <circle cx="9.5" cy="15" r="4" fill="#00D16C" />
    {/* Красный круг (справа снизу) */}
    <circle cx="15.5" cy="15.5" r="2.5" fill="#FF595F" />
  </svg>
);

export default AvitoIcon; 
 
 