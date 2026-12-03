# Error Formatting with Custom Messages

## Problem Statement
Zod currently provides basic error messages for validation errors, which can be cryptic and lack context for users. This task aims to enhance Zod's error handling by allowing users to customize error messages for better user experience.

## Requirements
- Add a new option to Zod schemas to allow users to specify custom error messages for validation errors.
- Ensure that the custom error messages are applied correctly and can be overridden by default error messages.
- Provide a clear and concise API for specifying custom error messages.
- Implement error message formatting that respects the structure of the original error messages.
- Ensure that the custom error messages are easily accessible and can be used in different parts of the application.

## Expected Behavior
- When a Zod schema is validated and fails, users should be able to specify custom error messages for specific validation errors.
- Custom error messages should override default error messages when specified.
- The custom error messages should be easily accessible and can be used in different parts of the application.
- Error message formatting should respect the structure of the original error messages.
- The custom error messages should be clear and concise, providing context and user-friendly error messages.

## Acceptance Criteria
- The custom error messages should be applied correctly and can be overridden by default error messages.
- The custom error messages should be easily accessible and can be used in different parts of the application.
- Error message formatting should respect the structure of the original error messages.
- The custom error messages should be clear and concise, providing context and user-friendly error messages.
- The custom error messages should be tested with various validation scenarios to ensure they work as expected.

## Edge Cases
- Handling of complex error structures and nested schemas.
- Handling of different types of validation errors (e.g., required fields, type mismatches, etc.).
- Handling of custom error messages that are not strings.
- Handling of custom error messages that are not easily accessible.
- Handling of custom error messages that are not clear and concise.

## Technical Constraints
- The custom error messages should be implemented in a way that does not impact the performance of Zod.
- The custom error messages should be implemented in a way that does not affect the readability of the Zod codebase.
- The custom error messages should be implemented in a way that does not affect the maintainability of the Zod codebase.
- The custom error messages should be implemented in a way that does not affect the compatibility of Zod with other libraries.
- The custom error messages should be implemented in a way that does not affect the security of Zod.

## Relevant Files
- `packages/zod/zod.ts`
