// Run the scripts of a generated page without a browser, edit fields, print what is drawn.
// node run_page.js <index.html> '[["field", value], ...]'   (no value: the field is emptied)
const fs = require('fs');
const vm = require('vm');

const html = fs.readFileSync(process.argv[2], 'utf8');
const edits = JSON.parse(process.argv[3]);
const drawn = [];
const errors = [];
global.window = global;
global.document = { getElementById: () => ({}) };
global.React = { createElement: (type, props) => ({ type, props }) };
global.ReactDOM = { render: (element) => drawn.push(element.props) };
console.log = console.warn = () => {};
console.error = (...args) => errors.push(args.join(' '));

for (const [, script] of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) vm.runInThisContext(script);
for (const [field, value] of edits) {
    const form = drawn[drawn.length - 1];
    const formData = { ...form.formData, [field]: value };
    if (value === undefined) delete formData[field];
    form.onChange({ formData });
}
const { formData } = drawn[drawn.length - 1];
process.stdout.write(JSON.stringify({ formData, draws: drawn.length, errors }));
