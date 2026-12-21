import { describe, expect, it } from "vitest";
import {
  filenameFromDisposition,
  formatAttributeValue,
  packageFileName,
  parseAttributeValue,
  slugify,
} from "./lib";

describe("slugify", () => {
  it("lowercases and replaces invalid characters", () => {
    expect(slugify("Demo Web / 1")).toBe("demo_web_1");
  });

  it("prefixes labels that start with a digit", () => {
    expect(slugify("1st project")).toBe("t_1st_project");
  });

  it("falls back when empty", () => {
    expect(slugify("   ")).toBe("resource");
  });
});

describe("parseAttributeValue", () => {
  it("parses booleans and numbers", () => {
    expect(parseAttributeValue("true")).toBe(true);
    expect(parseAttributeValue("false")).toBe(false);
    expect(parseAttributeValue("443")).toBe(443);
    expect(parseAttributeValue("10.5")).toBe(10.5);
  });

  it("parses references written as @label.attr", () => {
    expect(parseAttributeValue("@vpc.id")).toEqual({ $ref: "vpc.id" });
  });

  it("keeps other values as strings", () => {
    expect(parseAttributeValue("us-east-1")).toBe("us-east-1");
  });

  it("returns empty string for blank input", () => {
    expect(parseAttributeValue("   ")).toBe("");
  });
});

describe("formatAttributeValue", () => {
  it("round-trips references", () => {
    expect(formatAttributeValue({ $ref: "vpc.id" })).toBe("@vpc.id");
  });

  it("formats primitives", () => {
    expect(formatAttributeValue(443)).toBe("443");
    expect(formatAttributeValue(true)).toBe("true");
    expect(formatAttributeValue("us-east-1")).toBe("us-east-1");
  });

  it("serializes complex values", () => {
    expect(formatAttributeValue(["a", "b"])).toBe('["a","b"]');
  });
});

describe("filenameFromDisposition", () => {
  it("extracts a quoted filename", () => {
    expect(filenameFromDisposition('attachment; filename="demo.zip"', "x.zip")).toBe("demo.zip");
  });

  it("falls back when absent", () => {
    expect(filenameFromDisposition(null, "fallback.zip")).toBe("fallback.zip");
  });
});

describe("packageFileName", () => {
  it("preserves hyphens for a normal project name", () => {
    expect(packageFileName("e2e-web")).toBe("e2e-web.zip");
  });

  it("replaces spaces and slashes", () => {
    expect(packageFileName("My Demo/Project")).toBe("My-Demo-Project.zip");
  });

  it("falls back for an empty name", () => {
    expect(packageFileName("   ")).toBe("terraform-project.zip");
  });
});