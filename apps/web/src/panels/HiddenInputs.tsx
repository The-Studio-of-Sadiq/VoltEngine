import { useApp } from "../app/controller";

export function HiddenInputs() {
  const {
    cgmesInput,
    compareInput,
    compareWithFile,
    dxfInput,
    fileInput,
    handleOpenedFile,
    importRawFile,
    importTextFile,
    rawInput,
  } = useApp();

  return (
    <>
      <input ref={fileInput} hidden type="file" accept=".json,.volt.json" onChange={(event) => {
        const file = event.target.files?.[0];
        if (file) void handleOpenedFile(file);
        event.currentTarget.value = "";
      }} />
      <input ref={rawInput} hidden type="file" accept=".raw,.txt" onChange={(event) => {
        const file = event.target.files?.[0];
        if (file) void importRawFile(file);
        event.currentTarget.value = "";
      }} />
      <input ref={cgmesInput} hidden type="file" accept=".xml,.cim,.txt" onChange={(event) => {
        const file = event.target.files?.[0];
        if (file) void importTextFile(file, "/import/cgmes", "CGMES", true);
        event.currentTarget.value = "";
      }} />
      <input ref={dxfInput} hidden type="file" accept=".dxf" onChange={(event) => {
        const file = event.target.files?.[0];
        if (file) void importTextFile(file, "/import/dxf", "DXF", false);
        event.currentTarget.value = "";
      }} />
      <input ref={compareInput} hidden type="file" accept=".json,.volt.json" onChange={(event) => {
        const file = event.target.files?.[0];
        if (file) void compareWithFile(file);
        event.currentTarget.value = "";
      }} />
    </>
  );
}
