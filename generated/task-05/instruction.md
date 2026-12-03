# Schema Diffing with Detailed Changes

## Problem Statement
Develop a feature that allows for the comparison of two Zod schemas and provides detailed changes between them, enabling users to understand schema modifications.

## Requirements
- Implement a function `diffSchemas` that takes two Zod schemas as input.
- The function should return an object containing detailed changes between the two schemas.
- Detailed changes should include added, removed, and modified fields.
- Each change should be represented as an object with properties like `type` (e.g., 'add', 'remove', 'modify'), `field` (the name of the field), and `value` (the new or modified value).
- The function should handle nested schemas and arrays of schemas.
- Ensure the function is robust and handles edge cases such as different types of schemas (e.g., string vs. number).

## Expected Behavior
- When comparing two identical schemas, the function should return an empty array.
- When comparing a schema with an empty schema, the function should return a list of all fields in the original schema.
- When comparing a schema with a modified schema, the function should return a list of changes.
- When comparing a schema with a nested schema, the function should handle nested changes appropriately.
- When comparing a schema with an array of schemas, the function should handle array changes and nested changes within the array elements.

## Acceptance Criteria
- The function should correctly identify and return all added, removed, and modified fields.
- The function should handle nested schemas and arrays of schemas correctly.
- The function should handle different types of schemas (e.g., string vs. number) correctly.
- The function should handle edge cases such as empty schemas and schemas with no changes correctly.

## Edge Cases
- Schemas with different types of fields (e.g., string vs. number).
- Schemas with different structures (e.g., different number of fields).
- Schemas with nested structures (e.g., arrays of objects).
- Schemas with arrays of schemas.
- Schemas with empty schemas.
- Schemas with no changes.

## Technical Constraints
- Use TypeScript for implementation.
- Ensure the function is well-documented and easy to understand.
- Use Vitest for testing the function.
- Ensure the function is efficient and handles large schemas gracefully.

## Relevant Files
- `packages/zod/zod.ts`
