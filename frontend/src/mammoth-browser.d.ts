declare module 'mammoth/mammoth.browser.min.js' {
  export interface MammothHtmlResult {
    value: string;
    messages: { type: string; message: string }[];
  }
  export function convertToHtml(input: { arrayBuffer: ArrayBuffer }): Promise<MammothHtmlResult>;
  const mammothBrowser: {
    convertToHtml: (input: { arrayBuffer: ArrayBuffer }) => Promise<MammothHtmlResult>;
  };
  export default mammothBrowser;
}
