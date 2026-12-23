// Run the scripts of a generated page without a browser, edit fields, print what is drawn.
// node run_page.js <index.html> '[["field", value], ...]'
// No value: the field is emptied. {"typed": "text"}: typed into the page's built-in form.
const fs = require('fs');
const vm = require('vm');

const html = fs.readFileSync(process.argv[2], 'utf8');
const edits = JSON.parse(process.argv[3]);
const drawn = [];
const errors = [];
global.window = global;
global.document = { getElementById: () => ({}) };
global.React = { createElement: (type, props, ...children) => ({ type, props, children: children.flat() }) };
global.ReactDOM = { render: (element) => drawn.push(element.props) };
console.log = console.warn = () => {};
console.error = (...args) => errors.push(args.join(' '));

function findInput(element, field) {
    if (!element || !element.props) return undefined;
    if (element.type === 'input' && element.props.name === field) return element.props;
    return element.children.map((child) => findInput(child, field)).find(Boolean);
}

// Key by key: a text input is drawn again after each one. A number input keeps what is typed.
function typeInto(field, text) {
    const input = () => findInput(window.SimpleFormComponent(drawn[drawn.length - 1]), field);
    const enter = (value) => input().onChange({ target: { value } });
    if (input().type === 'number' || !text) return enter(text);
    enter('');
    for (const key of text) enter(String(input().value) + key);
}

for (const [, script] of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) vm.runInThisContext(script);
for (const [field, value] of edits) {
    const form = drawn[drawn.length - 1];
    if (value && value.typed !== undefined) {
        typeInto(field, value.typed);
        continue;
    }
    const formData = { ...form.formData, [field]: value };
    if (value === undefined) delete formData[field];
    form.onChange({ formData });
}
const { formData } = drawn[drawn.length - 1];
process.stdout.write(JSON.stringify({ formData, draws: drawn.length, errors }));
