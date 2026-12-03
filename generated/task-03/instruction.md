# Batch Validation with Parallel Execution

## Problem Statement
Currently, Zod's validation process is synchronous, which can be inefficient for large datasets. This task aims to enhance the performance of Zod by allowing batch validation to be executed in parallel.

## Requirements
- Implement a new method in Zod that allows for parallel execution of validation on multiple schemas.
- Ensure that the method can handle multiple schemas concurrently without blocking the main thread.
- Provide a way to specify the number of parallel executions to control the balance between performance and resource usage.
- Ensure that the method maintains the same validation logic as the synchronous version.

## Expected Behavior
- When calling the new batch validation method, multiple schemas should be validated simultaneously.
- The method should return a promise that resolves to an array of validation results, where each result corresponds to the validation of a single schema.
- The number of parallel executions can be controlled by a configuration option.
- The method should handle errors gracefully, returning an array of errors for each schema.

## Acceptance Criteria
- The batch validation method should be implemented in the `packages/zod/zod.ts` file.
- The method should be tested with various schemas and configurations to ensure it behaves as expected.
- The method should be documented in the Zod documentation, including examples of how to use it.
- The performance of the batch validation method should be measured and compared to the synchronous version.

## Edge Cases
- What happens if the number of parallel executions exceeds the available system resources?
- How should the method handle schemas that cannot be validated due to errors?
- What if the schemas are very large and cannot be loaded into memory at once?
- How should the method handle schemas that are not compatible with each other?

## Technical Constraints
- The implementation should not block the main thread during validation.
- The method should be efficient in terms of memory usage.
- The implementation should be compatible with TypeScript and pnpm.
- The method should be tested using Vitest.

## Relevant Files
- `packages/zod/zod.ts`
