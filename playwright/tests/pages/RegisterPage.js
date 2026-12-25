export class RegisterPage {
  constructor(page) {
    this.page = page;
    this.firstName = page.locator('[id="customer.firstName"]');
    this.lastName = page.locator('[id="customer.lastName"]');
    this.address = page.locator('[id="customer.address.street"]');
    this.city = page.locator('[id="customer.address.city"]');
    this.state = page.locator('[id="customer.address.state"]');
    this.zipCode = page.locator('[id="customer.address.zipCode"]');
    this.phoneNumber = page.locator('[id="customer.phoneNumber"]');
    this.ssn = page.locator('[id="customer.ssn"]');
    this.username = page.locator('[id="customer.username"]');
    this.password = page.locator('[id="customer.password"]');
    this.passwordConfirmation = page.locator('[id="repeatedPassword"]');
    this.registerButton = page.locator('input.button[value="Register"]');

    // Error message locators
    this.firstNameError = page.locator('[id="customer.firstName.errors"]');
    this.lastNameError = page.locator('[id="customer.lastName.errors"]');
    this.addressError = page.locator('[id="customer.address.street.errors"]');
    this.cityError = page.locator('[id="customer.address.city.errors"]');
    this.stateError = page.locator('[id="customer.address.state.errors"]');
    this.zipCodeError = page.locator('[id="customer.address.zipCode.errors"]');
    this.phoneNumberError = page.locator('[id="customer.phoneNumber.errors"]');
    this.ssnError = page.locator('[id="customer.ssn.errors"]');
    this.usernameError = page.locator('[id="customer.username.errors"]');
    this.passwordError = page.locator('[id="customer.password.errors"]');
    this.passwordConfirmationError = page.locator('[id="repeatedPassword.errors"]');

    this.title = page.locator('h1.title');
    this.successMessage = page.getByText('Your account was created successfully. You are now logged in.');
    this.logOutLink = page.getByRole('link', { name: 'Log Out' });
  }

  async open() {
    await this.page.goto('register.htm');
  }

  async fillForm(data) {
    if (data.firstName !== undefined) await this.firstName.fill(data.firstName);
    if (data.lastName !== undefined) await this.lastName.fill(data.lastName);
    if (data.address !== undefined) await this.address.fill(data.address);
    if (data.city !== undefined) await this.city.fill(data.city);
    if (data.state !== undefined) await this.state.fill(data.state);
    if (data.zipCode !== undefined) await this.zipCode.fill(data.zipCode);
    if (data.phoneNumber !== undefined) await this.phoneNumber.fill(data.phoneNumber);
    if (data.ssn !== undefined) await this.ssn.fill(data.ssn);
    if (data.username !== undefined) await this.username.fill(data.username);
    if (data.password !== undefined) await this.password.fill(data.password);
    if (data.passwordConfirmation !== undefined) await this.passwordConfirmation.fill(data.passwordConfirmation);
  }

  async submit() {
    await this.registerButton.click();
  }

  async logOut() {
    await this.logOutLink.click();
  }
}
