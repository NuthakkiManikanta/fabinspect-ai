# FabInspect AI project instructions

- Treat `documentation/CAPSTONE_CHARTER.md` as authoritative. Preserve its bytes and original dataset files. Record proposed deviations and evidence of guide approval separately.
- Work only on the authorised phase. Update `documentation/PROJECT_STATUS.md` after every phase and wait for user approval before advancing.
- Record only observed results, metrics, sources and approvals. Maintain traceability, configuration versions, seeds, tests and evidence.
- Group related captures and duplicates before splitting. Keep independent acceptance evidence sealed, including during preprocessing and calibration.
- Use normal images only for PatchCore and PaDiM training representations. Preserve strong reference implementations and use a common evaluation envelope.
- Keep components modular and maintainable. Support Windows and CPU, with optional CUDA on supported machines. Add automated tests for data, interfaces and failure paths.
- Surface inference errors and abstentions explicitly. Route them to degraded operation or review with logs and recovery evidence.
- Get permission before destructive actions, large downloads and long training runs. Use normal user permissions and preserve system settings.

- Develop in exactly ten phases across CP1 and CP2. Stop after each phase.
- Create folders only when needed. Test each implemented component and retain actual experimental evidence with reproducible configurations.
