// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const shared = window.SFG.shared;
  const encoder = new TextEncoder();

  const DEFAULT_XML_XSD = `<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:element name="payload">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="id" type="xs:int"/>
        <xs:element name="data" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>`;

  const DEFAULT_JSON_SCHEMA = `{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["id", "data"],
  "properties": {
    "id": {"type": "integer"},
    "data": {"type": "string"}
  },
  "additionalProperties": false
}`;

  function utf8Bytes(value) {
    return encoder.encode(String(value));
  }

  function byteLength(value) {
    return utf8Bytes(value).length;
  }

  function repeatAscii(char, length) {
    if (length <= 0) return "";
    return char.repeat(length);
  }

  function xmlEscape(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&apos;");
  }

  function localName(node) {
    return node?.localName || String(node?.nodeName || "").replace(/^.*:/, "");
  }

  function attr(node, name) {
    return node?.getAttribute?.(name) || node?.getAttribute?.(`xs:${name}`) || node?.getAttribute?.(`xsd:${name}`) || "";
  }

  function directChildren(node, name) {
    return Array.from(node?.children || []).filter((child) => localName(child) === name);
  }

  function firstDirectChild(node, name) {
    return directChildren(node, name)[0] || null;
  }

  function parseXmlDocument(text, label) {
    const doc = new DOMParser().parseFromString(String(text || ""), "application/xml");
    const parserError = doc.querySelector("parsererror");
    if (parserError) {
      throw new Error(`${label || "XML"} parse error: ${parserError.textContent.trim()}`);
    }
    return doc;
  }

  function normalizeXsdType(type) {
    const clean = String(type || "xs:string").replace(/^.*:/, "").toLowerCase();
    if (["int", "integer", "long", "short", "byte", "nonnegativeinteger", "positiveinteger"].includes(clean)) return "integer";
    if (["decimal", "double", "float"].includes(clean)) return "number";
    if (clean === "boolean") return "boolean";
    if (["date", "datetime"].includes(clean)) return clean;
    return "string";
  }

  function parseXsdSchema(schemaText) {
    const doc = parseXmlDocument(schemaText || DEFAULT_XML_XSD, "XSD");
    const schema = doc.documentElement;
    const globalComplexTypes = new Map();

    directChildren(schema, "complexType").forEach((node) => {
      const name = attr(node, "name");
      if (name) globalComplexTypes.set(name, node);
    });

    const rootElement = directChildren(schema, "element")[0];
    if (!rootElement) throw new Error("XSD must contain a top-level xs:element.");

    function parseElement(elementNode) {
      const name = attr(elementNode, "name") || attr(elementNode, "ref").split(":").pop();
      if (!name) throw new Error("XSD element without name/ref is not supported.");
      const minOccurs = Number(attr(elementNode, "minOccurs") || "1");
      const maxOccursRaw = attr(elementNode, "maxOccurs") || "1";
      const maxOccurs = maxOccursRaw === "unbounded" ? 1 : Math.max(1, Number(maxOccursRaw || "1"));
      const typeName = attr(elementNode, "type");
      let complexType = firstDirectChild(elementNode, "complexType");
      if (!complexType && typeName && !typeName.includes("string") && !typeName.includes("int") && !typeName.includes("decimal") && !typeName.includes("boolean")) {
        complexType = globalComplexTypes.get(typeName.replace(/^.*:/, "")) || null;
      }

      const sequence = complexType ? firstDirectChild(complexType, "sequence") : null;
      if (sequence) {
        return {
          name,
          type: "object",
          minOccurs,
          maxOccurs,
          children: directChildren(sequence, "element").map(parseElement)
        };
      }

      return {
        name,
        type: normalizeXsdType(typeName),
        minOccurs,
        maxOccurs,
        children: []
      };
    }

    return parseElement(rootElement);
  }

  function sampleXmlValue(type, padLength) {
    if (padLength && type === "string") return repeatAscii("A", padLength);
    if (type === "integer") return "1";
    if (type === "number") return "1.5";
    if (type === "boolean") return "true";
    if (type === "date") return "2026-01-01";
    if (type === "datetime") return "2026-01-01T00:00:00Z";
    if (type === "string") return "";
    return "";
  }

  function findFirstXmlStringPath(node, path = []) {
    const next = [...path, node.name];
    if (node.type === "string" && !node.children.length) return next;
    for (const child of node.children || []) {
      const result = findFirstXmlStringPath(child, next);
      if (result) return result;
    }
    return null;
  }

  function buildXmlNode(node, padPath, padLength, path = []) {
    const currentPath = [...path, node.name];
    const shouldPad = padPath && currentPath.join("/") === padPath.join("/");
    if (node.children && node.children.length) {
      return `<${node.name}>${node.children.map((child) => buildXmlNode(child, padPath, padLength, currentPath)).join("")}</${node.name}>`;
    }
    return `<${node.name}>${xmlEscape(sampleXmlValue(node.type, shouldPad ? padLength : 0))}</${node.name}>`;
  }

  function buildXmlFromXsd(schemaText, targetSize) {
    const schema = parseXsdSchema(schemaText);
    const padPath = findFirstXmlStringPath(schema);
    if (!padPath) throw new Error("XSD must contain at least one string element to absorb size padding.");
    const prefix = `<?xml version="1.0" encoding="UTF-8"?>\n`;
    const base = prefix + buildXmlNode(schema, padPath, 0);
    const missing = Number(targetSize) - byteLength(base);
    if (missing < 0) throw new Error(`Minimum XML size for this XSD is ${byteLength(base)} bytes.`);
    return prefix + buildXmlNode(schema, padPath, missing);
  }

  function validateXmlByXsd(xmlText, schemaText) {
    const checks = [];
    const pass = (label) => checks.push({ok: true, label});
    const fail = (label) => checks.push({ok: false, label});
    let xmlDoc;
    let schema;
    try {
      schema = parseXsdSchema(schemaText);
      pass("XSD parsed");
    } catch (error) {
      fail(error.message);
      return {ok: false, checks};
    }
    try {
      xmlDoc = parseXmlDocument(xmlText, "XML");
      pass("XML parsed");
    } catch (error) {
      fail(error.message);
      return {ok: false, checks};
    }

    function validateElement(element, rule, path) {
      if (!element || localName(element) !== rule.name) {
        fail(`${path}: expected element <${rule.name}>`);
        return;
      }
      pass(`${path}: element <${rule.name}> present`);
      if (rule.children && rule.children.length) {
        for (const childRule of rule.children) {
          const matches = Array.from(element.children || []).filter((child) => localName(child) === childRule.name);
          if (matches.length < childRule.minOccurs) {
            fail(`${path}/${childRule.name}: missing required element`);
            continue;
          }
          if (childRule.maxOccurs !== Infinity && matches.length > childRule.maxOccurs) {
            fail(`${path}/${childRule.name}: too many elements`);
          }
          if (matches[0]) validateElement(matches[0], childRule, `${path}/${childRule.name}`);
        }
        return;
      }
      validateSimpleValue((element.textContent || "").trim(), rule.type, path);
    }

    function validateSimpleValue(value, type, path) {
      if (type === "integer") {
        (/^-?\d+$/.test(value) ? pass : fail)(`${path}: integer value`);
      } else if (type === "number") {
        (/^-?(?:\d+|\d+\.\d+)$/.test(value) ? pass : fail)(`${path}: numeric value`);
      } else if (type === "boolean") {
        (/^(true|false|0|1)$/.test(value) ? pass : fail)(`${path}: boolean value`);
      } else if (type === "date") {
        (/^\d{4}-\d{2}-\d{2}$/.test(value) ? pass : fail)(`${path}: date value`);
      } else {
        pass(`${path}: string value`);
      }
    }

    validateElement(xmlDoc.documentElement, schema, schema.name);
    return {ok: checks.every((item) => item.ok), checks};
  }

  function parseJsonSchema(schemaText) {
    const schema = JSON.parse(schemaText || DEFAULT_JSON_SCHEMA);
    if (!schema || typeof schema !== "object") throw new Error("JSON Schema must be an object.");
    return schema;
  }

  function jsonTypeOf(value) {
    if (Array.isArray(value)) return "array";
    if (value === null) return "null";
    return typeof value;
  }

  function normalizeJsonType(schema) {
    const type = Array.isArray(schema?.type) ? schema.type[0] : schema?.type;
    if (type) return type;
    if (schema?.properties) return "object";
    if (schema?.items) return "array";
    return "string";
  }

  function buildJsonValue(schema, padState, path = []) {
    const type = normalizeJsonType(schema);
    if (type === "object") {
      const result = {};
      const properties = schema.properties || {};
      const required = new Set(schema.required || Object.keys(properties));
      for (const [key, childSchema] of Object.entries(properties)) {
        if (required.has(key) || Object.keys(properties).length <= 4) {
          result[key] = buildJsonValue(childSchema, padState, [...path, key]);
        }
      }
      if (!padState.used && schema.additionalProperties !== false) {
        result._padding = "";
        padState.path = [...path, "_padding"];
        padState.used = true;
      }
      return result;
    }
    if (type === "array") {
      return [buildJsonValue(schema.items || {type: "string"}, padState, [...path, "0"] )];
    }
    if (type === "integer") return 1;
    if (type === "number") return 1.5;
    if (type === "boolean") return true;
    if (type === "null") return null;
    if (!padState.used) {
      padState.path = path;
      padState.used = true;
      return "";
    }
    return "value";
  }

  function setJsonPath(value, path, nextValue) {
    let cursor = value;
    for (let i = 0; i < path.length - 1; i++) cursor = cursor[path[i]];
    cursor[path[path.length - 1]] = nextValue;
  }

  function buildJsonFromSchema(schemaText, targetSize) {
    const schema = parseJsonSchema(schemaText);
    const padState = {used: false, path: null};
    const doc = buildJsonValue(schema, padState);
    if (!padState.used || !padState.path) throw new Error("JSON Schema must contain a string field, or allow additionalProperties, to absorb size padding.");
    const base = JSON.stringify(doc, null, 2);
    const missing = Number(targetSize) - byteLength(base);
    if (missing < 0) throw new Error(`Minimum JSON size for this schema is ${byteLength(base)} bytes.`);
    setJsonPath(doc, padState.path, repeatAscii("A", missing));
    return JSON.stringify(doc, null, 2);
  }

  function validateJsonBySchema(jsonText, schemaText) {
    const checks = [];
    const pass = (label) => checks.push({ok: true, label});
    const fail = (label) => checks.push({ok: false, label});
    let schema;
    let value;
    try {
      schema = parseJsonSchema(schemaText);
      pass("JSON Schema parsed");
    } catch (error) {
      fail(error.message);
      return {ok: false, checks};
    }
    try {
      value = JSON.parse(jsonText);
      pass("JSON parsed");
    } catch (error) {
      fail(`JSON parse error: ${error.message}`);
      return {ok: false, checks};
    }

    function validate(value, schema, path) {
      const type = normalizeJsonType(schema);
      const actual = jsonTypeOf(value);
      if (type === "integer") {
        (Number.isInteger(value) ? pass : fail)(`${path}: integer`);
      } else if (type === "number") {
        (typeof value === "number" ? pass : fail)(`${path}: number`);
      } else if (type === "array") {
        (Array.isArray(value) ? pass : fail)(`${path}: array`);
        if (Array.isArray(value) && schema.items) value.forEach((item, index) => validate(item, schema.items, `${path}[${index}]`));
      } else if (type === "object") {
        (actual === "object" ? pass : fail)(`${path}: object`);
        if (actual !== "object") return;
        const properties = schema.properties || {};
        for (const key of schema.required || []) {
          (Object.prototype.hasOwnProperty.call(value, key) ? pass : fail)(`${path}.${key}: required`);
        }
        for (const [key, childSchema] of Object.entries(properties)) {
          if (Object.prototype.hasOwnProperty.call(value, key)) validate(value[key], childSchema, `${path}.${key}`);
        }
        if (schema.additionalProperties === false) {
          for (const key of Object.keys(value)) {
            if (!Object.prototype.hasOwnProperty.call(properties, key)) fail(`${path}.${key}: additional property not allowed`);
          }
        }
      } else if (type === "boolean") {
        (typeof value === "boolean" ? pass : fail)(`${path}: boolean`);
      } else if (type === "null") {
        (value === null ? pass : fail)(`${path}: null`);
      } else {
        (typeof value === "string" ? pass : fail)(`${path}: string`);
        if (schema.minLength != null) (String(value).length >= schema.minLength ? pass : fail)(`${path}: minLength ${schema.minLength}`);
        if (schema.maxLength != null) (String(value).length <= schema.maxLength ? pass : fail)(`${path}: maxLength ${schema.maxLength}`);
      }
      if (schema.enum) (schema.enum.includes(value) ? pass : fail)(`${path}: enum`);
      if (Object.prototype.hasOwnProperty.call(schema, "const")) (value === schema.const ? pass : fail)(`${path}: const`);
      if (typeof value === "number") {
        if (schema.minimum != null) (value >= schema.minimum ? pass : fail)(`${path}: minimum ${schema.minimum}`);
        if (schema.maximum != null) (value <= schema.maximum ? pass : fail)(`${path}: maximum ${schema.maximum}`);
      }
    }

    validate(value, schema, "$ ".trim());
    return {ok: checks.every((item) => item.ok), checks};
  }


  function minimumXmlSizeFromXsd(schemaText) {
    const schema = parseXsdSchema(schemaText || DEFAULT_XML_XSD);
    const padPath = findFirstXmlStringPath(schema);
    if (!padPath) throw new Error("XSD must contain at least one string element to absorb size padding.");
    return byteLength(`<?xml version="1.0" encoding="UTF-8"?>\n` + buildXmlNode(schema, padPath, 0));
  }

  function minimumJsonSizeFromSchema(schemaText) {
    const schema = parseJsonSchema(schemaText || DEFAULT_JSON_SCHEMA);
    const padState = {used: false, path: null};
    const doc = buildJsonValue(schema, padState);
    if (!padState.used || !padState.path) throw new Error("JSON Schema must contain a string field, or allow additionalProperties, to absorb size padding.");
    return byteLength(JSON.stringify(doc, null, 2));
  }

  Object.assign(shared, {
    DEFAULT_XML_XSD,
    DEFAULT_JSON_SCHEMA,
    utf8Bytes,
    byteLength,
    minimumXmlSizeFromXsd,
    minimumJsonSizeFromSchema,
    buildXmlFromXsd,
    validateXmlByXsd,
    buildJsonFromSchema,
    validateJsonBySchema
  });
})();
